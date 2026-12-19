"""Check every translation and build the GitHub Pages site.

For each version directory (e.g. 5.0/) and each language in it (e.g. 5.0/cs/),
the PO files are checked with gettext (msgfmt, msgcmp) and their headers
against what DSW reads on upload, then copied unchanged to the site:

  <version>/<code>/wizard.po   application translation, ready to upload
  <version>/<code>/mail.po     email translation, ready to upload
  <version>/wizard.pot         message templates for new translations
  <version>/mail.pot
  latest/...                   the same files for the newest version
  knowledge-models/<id>/<version>/<code>.po   knowledge model locales
  templates/<id>/<version>/<code>.po          document template locales
  .../<id>/latest/...          the same files for the newest version of each
  glossary/                    shared terminology (see glossary/README.md)
  index.json                   machine-readable list of everything above
  **/index.html                pages for people, see pages.py

Usage:
  python scripts/build_site.py -o _site/

Exits with 1 and lists every problem if any check fails. Needs GNU gettext.
"""
import argparse
import configparser
import csv
import json
import pathlib
import re
import shutil
import subprocess
import sys

from pages import CONTENT_KINDS, write_pages

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent

VERSION_RE = re.compile(r'^\d+\.\d+$')
SEMVER_RE = re.compile(r'^\d+\.\d+\.\d+$')
CODE_RE = re.compile(r'^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$')
# PO file in a language dir -> POT file in its version dir
COMPONENTS = {'wizard.po': 'wizard.pot', 'mail.po': 'mail.pot'}
# Translator credit lines like "# Jana Nováková <jana@example.org>, 2025."
CREDIT_RE = re.compile(r'^# ([^<\n]+?) <([^>]*)>, [\d, ]+\.$', re.M)
BOT_EMAIL_RE = re.compile(r'noreply|weblate', re.I)
GLOSSARY_COLUMNS = ['term', 'translation', 'note']
# contributors.csv: column -> what its value must look like
PERSON_COLUMNS = {
    'name': re.compile(r'.+'),
    'orcid': re.compile(r'(\d{4}-){3}\d{3}[\dX]|'),
    'github': re.compile(r'[A-Za-z0-9-]+|'),
    'homepage': re.compile(r'https?://\S+|'),
}


def header_fields(path: pathlib.Path) -> dict[str, str]:
    """Fields of the PO header entry (msgid "")."""
    text = path.read_text(encoding='utf-8')
    match = re.search(r'^msgid ""\nmsgstr ((?:".*"\n?)+)', text, re.M)
    if not match:
        return {}
    value = ''.join(re.findall(r'"(.*)"', match.group(1))).replace('\\n', '\n')
    return dict(line.split(': ', 1) for line in value.split('\n') if ': ' in line)


def check_header(po: pathlib.Path, pot: pathlib.Path, code: str) -> list[str]:
    fields, expected = header_fields(po), header_fields(pot).get('Project-Id-Version')
    problems = []
    if fields.get('Language') != code:
        problems.append(f'{po}: header "Language" must be "{code}", '
                        f'is "{fields.get("Language", "")}"')
    if not fields.get('X-Display-Name'):
        problems.append(f'{po}: header "X-Display-Name" must be the language name '
                        f'in that language, such as Deutsch')
    if fields.get('Project-Id-Version') != expected:
        problems.append(f'{po}: header "Project-Id-Version" must be "{expected}" '
                        f'as in {pot.name}, is "{fields.get("Project-Id-Version", "")}"')
    return problems


def contributors(po: pathlib.Path) -> list[str]:
    """Names from the translator credit comments, without bots, first come first."""
    names = []
    for name, email in CREDIT_RE.findall(po.read_text(encoding='utf-8')):
        if not BOT_EMAIL_RE.search(email) and name not in names:
            names.append(name)
    return names


def read_people(path: pathlib.Path) -> tuple[dict[str, dict], list[str]]:
    """Links of contributors from contributors.csv, by the name in their PO credit lines."""
    people, problems = {}, []
    if not path.is_file():
        return people, problems
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(PERSON_COLUMNS):
            return people, [f'{path}: columns must be {",".join(PERSON_COLUMNS)}']
        for line, row in enumerate(reader, start=2):
            if row['name'] in people:
                problems.append(f'{path}:{line}: "{row["name"]}" is listed more than once')
            problems += [f'{path}:{line}: "{row[column]}" is not a valid {column}'
                         for column, pattern in PERSON_COLUMNS.items() if not pattern.fullmatch(row[column] or '')]
            people[row['name']] = {column: row[column] for column in PERSON_COLUMNS if row[column]}
    return people, problems


def read_about(item_dir: pathlib.Path) -> tuple[dict, list[str]]:
    """Name, description and links of a knowledge model or template, from its about.ini."""
    path = item_dir / 'about.ini'
    parser = configparser.ConfigParser(delimiters=('=',), interpolation=None)
    parser.optionxform = str  # link labels keep their case
    try:
        parser.read(path, encoding='utf-8')  # a missing file is reported as missing fields below
    except (configparser.Error, UnicodeDecodeError) as e:
        return {'name': item_dir.name, 'description': '', 'links': {}}, [f'{path}: {e}']
    about = {key: parser.get('about', key, fallback='') for key in ('name', 'description')}
    about['links'] = dict(parser['links']) if parser.has_section('links') else {}
    problems = [f'{path}: "{key}" is missing in [about]' for key in ('name', 'description') if not about[key]]
    problems += [f'{path}: link "{label}" must start with https://'
                 for label, url in about['links'].items() if not url.startswith('https://')]
    return about, problems


def check_glossary(glossary: pathlib.Path) -> list[str]:
    terms_file = glossary / 'terms.csv'
    if not terms_file.is_file():
        return []
    with terms_file.open(encoding='utf-8', newline='') as f:
        terms = [row['term'] for row in csv.DictReader(f)]
    problems = [f'{terms_file}: "{t}" is listed more than once'
                for t in sorted({t for t in terms if terms.count(t) > 1})]
    for lang_file in sorted(glossary.glob('*.csv')):
        if lang_file == terms_file:
            continue
        with lang_file.open(encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != GLOSSARY_COLUMNS:
                problems.append(f'{lang_file}: columns must be {",".join(GLOSSARY_COLUMNS)}')
                continue
            for line, row in enumerate(reader, start=2):
                if row['term'] not in terms:
                    problems.append(f'{lang_file}:{line}: "{row["term"]}" is not in terms.csv; '
                                    'add it there first')
    return problems


def read_glossary(glossary: pathlib.Path) -> list[dict]:
    """Every term with its definition and translations by language code."""
    def rows(path):
        with path.open(encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f))
    terms = [{**row, 'translations': {}} for row in rows(glossary / 'terms.csv')]
    by_term = {term['term']: term for term in terms}
    for path in sorted(glossary.glob('*.csv')):
        if path.name != 'terms.csv':
            for row in rows(path):
                by_term[row['term']]['translations'][path.stem] = (row['translation'], row['note'])
    return terms


def find_versions(root: pathlib.Path) -> list[pathlib.Path]:
    dirs = [d for d in root.iterdir() if d.is_dir() and VERSION_RE.match(d.name)]
    return sorted(dirs, key=lambda d: tuple(int(p) for p in d.name.split('.')), reverse=True)


def check_po(po: pathlib.Path, pot: pathlib.Path) -> list[str]:
    """Return problems found by gettext; header warnings are not problems."""
    problems = []
    result = subprocess.run(['msgfmt', '--check', '-o', '/dev/null', str(po)],
                            capture_output=True, text=True)
    if result.returncode != 0:
        problems.append(result.stderr.strip())
    result = subprocess.run(['msgcmp', '--use-untranslated', '--use-fuzzy', str(po), str(pot)],
                            capture_output=True, text=True)
    if result.returncode != 0:
        problems.append(f'{po}: not in sync with {pot.name}, run msgmerge (see CONTRIBUTING.md)\n'
                        + result.stderr.strip())
    return problems


def statistics(po: pathlib.Path) -> dict[str, int]:
    result = subprocess.run(['msgfmt', '--statistics', '-o', '/dev/null', str(po)],
                            capture_output=True, text=True, check=True)
    stats = {}
    for key in ('translated', 'fuzzy', 'untranslated'):
        match = re.search(rf'(\d+) {key}', result.stderr)
        stats[key] = int(match.group(1)) if match else 0
    total = sum(stats.values())
    stats['percent'] = round(100 * stats['translated'] / total) if total else 0
    return stats


def build_version(version_dir: pathlib.Path, site: pathlib.Path, people: dict) -> tuple[dict, list[str]]:
    problems = []
    out_dir = site / version_dir.name
    out_dir.mkdir(parents=True)
    pots = {}
    for pot_name in COMPONENTS.values():
        pot = version_dir / pot_name
        if not pot.is_file():
            problems.append(f'{pot}: missing')
            continue
        shutil.copy(pot, out_dir / pot_name)
        pots[pot_name.removesuffix('.pot')] = f'{version_dir.name}/{pot_name}'

    locales = []
    for locale_dir in sorted(d for d in version_dir.iterdir() if d.is_dir()):
        code = locale_dir.name
        if not CODE_RE.match(code):
            problems.append(f'{locale_dir}: directory name must be a language code like cs or pt-BR')
            continue
        locale_problems = []
        for po_name, pot_name in COMPONENTS.items():
            po = locale_dir / po_name
            if not po.is_file():
                locale_problems.append(f'{po}: missing')
            elif (version_dir / pot_name).is_file():
                locale_problems += check_po(po, version_dir / pot_name)
            if po.is_file() and (version_dir / pot_name).is_file():
                locale_problems += check_header(po, version_dir / pot_name, code)
        if locale_problems:
            problems += locale_problems
            continue
        shutil.copytree(locale_dir, out_dir / code)
        wizard = locale_dir / 'wizard.po'
        names = contributors(wizard) + [n for n in contributors(locale_dir / 'mail.po')
                                        if n not in contributors(wizard)]
        entry = {'code': code, 'name': header_fields(wizard)['X-Display-Name'],
                 'contributors': [people.get(n, {'name': n}) for n in names]}
        for po_name in COMPONENTS:
            path = f'{version_dir.name}/{code}/{po_name}'
            entry[po_name.removesuffix('.po')] = {'path': path, **statistics(site / path)}
        locales.append(entry)
    return {'version': version_dir.name, 'pot': pots, 'locales': locales}, problems


def build_content(kind: str, kind_dir: pathlib.Path, site: pathlib.Path,
                  people: dict) -> tuple[list, list[str]]:
    """Knowledge models or templates: <id>/about.ini and <version>/{messages.pot,<code>.po}.

    <id> is the whole DSW identifier, such as dsw.root; it can have any number of dots.
    An item without versions is listed too, as one that waits for its first translation.
    """
    items, problems = [], []
    for item_dir in sorted(d for d in kind_dir.iterdir() if d.is_dir()):
        rel = f'{kind}/{item_dir.name}'
        version_dirs = sorted((d for d in item_dir.iterdir() if d.is_dir() and SEMVER_RE.match(d.name)),
                              key=lambda d: tuple(int(p) for p in d.name.split('.')), reverse=True)
        problems += [f'{d}: must be a version like 1.2.3' for d in item_dir.iterdir()
                     if d.is_dir() and not SEMVER_RE.match(d.name)]
        about, about_problems = read_about(item_dir)
        problems += about_problems
        versions = []
        for version_dir in version_dirs:
            pot = version_dir / 'messages.pot'
            if not pot.is_file():
                problems.append(f'{pot}: missing')
                continue
            coordinate = f'{item_dir.name}:{version_dir.name}'
            found = header_fields(pot).get('Project-Id-Version', '')
            if found.split(' ')[0] != coordinate:  # dsw-tdk writes "<id>:<version> <version>"
                problems.append(f'{pot}: header "Project-Id-Version" must be "{coordinate}" as in the directory '
                                f'names, is "{found}"')
            out_dir = site / rel / version_dir.name
            out_dir.mkdir(parents=True)
            shutil.copy(pot, out_dir / pot.name)
            locales = []
            for po in sorted(version_dir.glob('*.po')):
                code = po.stem
                if not CODE_RE.match(code):
                    problems.append(f'{po}: file name must be a language code like cs.po or pt-BR.po')
                    continue
                po_problems = check_po(po, pot) + check_header(po, pot, code)
                if po_problems:
                    problems += po_problems
                    continue
                shutil.copy(po, out_dir / po.name)
                path = f'{rel}/{version_dir.name}/{po.name}'
                locales.append({'code': code, 'name': header_fields(po)['X-Display-Name'],
                                'contributors': [people.get(n, {'name': n}) for n in contributors(po)],
                                'path': path, **statistics(po)})
            versions.append({'version': version_dir.name,
                             'pot': f'{rel}/{version_dir.name}/messages.pot', 'locales': locales})
        items.append({'id': item_dir.name, **about, 'path': rel,
                      'latest': versions[0]['version'] if versions else None, 'versions': versions})
    return items, problems


def build_site(root: pathlib.Path, site: pathlib.Path) -> list[str]:
    if site.exists():
        shutil.rmtree(site)
    site.mkdir(parents=True)
    people, problems = read_people(root / 'contributors.csv')
    versions = []
    for version_dir in find_versions(root):
        version, version_problems = build_version(version_dir, site, people)
        versions.append(version)
        problems += version_problems
    if not versions:
        return [f'{root}: no version directories (like 5.0/) found']
    latest = versions[0]['version']
    glossary = []
    if (root / 'glossary' / 'terms.csv').is_file():
        glossary_problems = check_glossary(root / 'glossary')
        problems += glossary_problems
        shutil.copytree(root / 'glossary', site / 'glossary')
        if not glossary_problems:
            glossary = read_glossary(root / 'glossary')
    index = {'latest': latest, 'versions': versions}
    for kind, info in CONTENT_KINDS.items():
        index[info['key']] = []
        if (root / kind).is_dir():
            index[info['key']], kind_problems = build_content(kind, root / kind, site, people)
            problems += kind_problems
    (site / 'index.json').write_text(json.dumps(index, indent=2, ensure_ascii=False) + '\n',
                                     encoding='utf-8')
    write_pages(index, glossary, site)
    shutil.copytree(ROOT_DIR / 'assets', site / 'assets')
    # latest/ copies are made after the pages, so they carry a page too
    shutil.copytree(site / latest, site / 'latest')
    for info in CONTENT_KINDS.values():
        for item in filter(lambda i: i['latest'], index[info['key']]):
            shutil.copytree(site / item['path'] / item['latest'], site / item['path'] / 'latest')
    (site / '.nojekyll').touch()
    return problems


def main():
    parser = argparse.ArgumentParser(description='Check translations and build the site')
    parser.add_argument('-o', '--output', type=pathlib.Path, default=pathlib.Path('_site'),
                        help='Output directory (default: _site), replaced if it exists')
    parser.add_argument('--root', type=pathlib.Path, default=ROOT_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args()
    problems = build_site(args.root, args.output)
    if problems:
        print(f'\n{len(problems)} problem(s) found:', file=sys.stderr)
        for problem in problems:
            print(f'\n* {problem}', file=sys.stderr)
        sys.exit(1)
    print(f'Site built in {args.output}')


if __name__ == '__main__':
    main()
