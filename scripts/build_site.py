"""Check every translation and build the GitHub Pages site.

For each version directory (e.g. 5.0/) and each language in it (e.g. 5.0/cs/),
the PO files are checked with gettext (msgfmt, msgcmp) and their headers
against what DSW reads on upload, then copied unchanged to the site:

  <version>/<code>/wizard.po   application translation, ready to upload
  <version>/<code>/mail.po     email translation, ready to upload
  <version>/wizard.pot         message templates for new translations
  <version>/mail.pot
  latest/...                   the same files for the newest version
  knowledge-models/<org>/<id>/<version>/<code>.po   knowledge model locales
  templates/<org>/<id>/<version>/<code>.po          document template locales
  .../<org>/<id>/latest/...    the same files for the newest version of each
  glossary/                    shared terminology (see glossary/README.md)
  index.json                   machine-readable list of everything above
  index.html                   overview for people

Usage:
  python scripts/build_site.py -o _site/

Exits with 1 and lists every problem if any check fails. Needs GNU gettext.
"""
import argparse
import html
import json
import pathlib
import re
import shutil
import subprocess
import csv
import sys

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
REPO_URL = 'https://github.com/ds-wizard/translations-hub'
SITE_URL = 'https://ds-wizard.org/translations-hub'
DISCORD_URL = 'https://discord.gg/MW3H9tdMcT'
GUIDE_URL = ('https://guide.ds-wizard.org/en/latest/application/administration/'
             'settings/translations/index.html')

VERSION_RE = re.compile(r'^\d+\.\d+$')
SEMVER_RE = re.compile(r'^\d+\.\d+\.\d+$')
# Directory -> (index.json key, heading); each holds <org>/<id>/<version>/messages.pot + <code>.po
CONTENT_KINDS = {
    'knowledge-models': ('knowledgeModels', 'Knowledge models'),
    'templates': ('documentTemplates', 'Document templates'),
}
CODE_RE = re.compile(r'^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$')
# PO file in a language dir -> POT file in its version dir
COMPONENTS = {'wizard.po': 'wizard.pot', 'mail.po': 'mail.pot'}
# Translator credit lines like "# Jana Nováková <jana@example.org>, 2025."
CREDIT_RE = re.compile(r'^# ([^<\n]+?) <([^>]*)>, [\d, ]+\.$', re.M)
BOT_EMAIL_RE = re.compile(r'noreply|weblate', re.I)
GLOSSARY_COLUMNS = ['term', 'translation', 'note']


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


def build_version(version_dir: pathlib.Path, site: pathlib.Path) -> tuple[dict, list[str]]:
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
                 'contributors': names}
        for po_name in COMPONENTS:
            path = f'{version_dir.name}/{code}/{po_name}'
            entry[po_name.removesuffix('.po')] = {'path': path, **statistics(site / path)}
        locales.append(entry)
    return {'version': version_dir.name, 'pot': pots, 'locales': locales}, problems


def build_content(kind: str, kind_dir: pathlib.Path, site: pathlib.Path) -> tuple[list, list[str]]:
    """Knowledge models or templates: <org>/<id>/<version>/messages.pot and <code>.po."""
    items, problems = [], []
    for item_dir in sorted(d for org in kind_dir.iterdir() if org.is_dir()
                           for d in org.iterdir() if d.is_dir()):
        rel = f'{kind}/{item_dir.parent.name}/{item_dir.name}'
        version_dirs = sorted((d for d in item_dir.iterdir() if d.is_dir() and SEMVER_RE.match(d.name)),
                              key=lambda d: tuple(int(p) for p in d.name.split('.')), reverse=True)
        problems += [f'{d}: must be a version like 1.2.3' for d in item_dir.iterdir()
                     if d.is_dir() and not SEMVER_RE.match(d.name)]
        versions = []
        for version_dir in version_dirs:
            pot = version_dir / 'messages.pot'
            if not pot.is_file():
                problems.append(f'{pot}: missing')
                continue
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
                                'contributors': contributors(po), 'path': path,
                                **statistics(po)})
            versions.append({'version': version_dir.name,
                             'pot': f'{rel}/{version_dir.name}/messages.pot', 'locales': locales})
        if versions:
            shutil.copytree(site / rel / versions[0]['version'], site / rel / 'latest')
            items.append({'id': f'{item_dir.parent.name}:{item_dir.name}', 'path': rel,
                          'latest': versions[0]['version'], 'versions': versions})
    return items, problems


def bar(stats: dict, label: str, path: str) -> str:
    pct = stats['percent']
    detail = f'{stats["translated"]} translated, {stats["fuzzy"]} need review, {stats["untranslated"]} to do'
    return (f'<td><div class="bar" title="{detail}"><span style="width:{pct}%"></span></div>'
            f'<div class="cell"><span>{pct}%</span>'
            f'<a href="{path}" download aria-label="Download {label} PO file">{path.rsplit("/", 1)[1]}</a>'
            f'</div></td>')


def render_html(index: dict) -> str:
    esc = html.escape
    sections = []
    for i, version in enumerate(index['versions']):
        v = version['version']
        rows = []
        for loc in sorted(version['locales'], key=lambda l: -l['wizard']['percent']):
            code = loc['code']
            rows.append(
                f'<tr id="{esc(code) if i == 0 else f"{v}-{esc(code)}"}">'
                f'<th scope="row">{esc(loc["name"])} <code>{esc(code)}</code></th>'
                + bar(loc['wizard'], f'{loc["name"]} application', loc['wizard']['path'])
                + bar(loc['mail'], f'{loc["name"]} email', loc['mail']['path'])
                + f'<td class="small">{esc(", ".join(loc["contributors"])) or "Looking for translators"}</td></tr>')
        table = (f'<table><thead><tr><th scope="col">Language</th><th scope="col">Application</th>'
                 f'<th scope="col">Emails</th><th scope="col">Translated by</th></tr></thead>'
                 f'<tbody>{"".join(rows)}</tbody></table>'
                 f'<p class="small">Starting a new language? Use the templates '
                 f'<a href="{version["pot"].get("wizard", "")}">wizard.pot</a> and '
                 f'<a href="{version["pot"].get("mail", "")}">mail.pot</a>.</p>')
        title = f'DSW {v}' + (' (latest)' if i == 0 else '')
        if i == 0:
            sections.append(f'<section><h2>{title}</h2>{table}</section>')
        else:
            sections.append(f'<details><summary>{title}</summary>{table}</details>')

    for key, title in CONTENT_KINDS.values():
        if not index.get(key):
            continue
        parts = []
        for item in index[key]:
            latest_version = item['versions'][0]
            rows = ''.join(
                f'<tr id="{esc(item["id"])}-{esc(loc["code"])}">'
                f'<th scope="row">{esc(loc["name"])} <code>{esc(loc["code"])}</code></th>'
                + bar(loc, f'{loc["name"]} {item["id"]}', loc['path'])
                + f'<td class="small">{esc(", ".join(loc["contributors"])) or "Looking for translators"}</td></tr>'
                for loc in sorted(latest_version['locales'], key=lambda l: -l['percent']))
            older = ', '.join(f'<a href="{REPO_URL}/tree/main/{item["path"]}/{v["version"]}">{v["version"]}</a>'
                              for v in item['versions'][1:])
            parts.append(
                f'<h3 id="{esc(item["id"])}">{esc(item["id"])} <span class="small">{esc(item["latest"])}</span></h3>'
                f'<table><thead><tr><th scope="col">Language</th><th scope="col">Translation</th>'
                f'<th scope="col">Translated by</th></tr></thead><tbody>{rows}</tbody></table>'
                f'<p class="small">Template for new languages: <a href="{latest_version["pot"]}">messages.pot</a>.'
                + (f' Older versions: {older}.' if older else '') + '</p>')
        sections.append(f'<section><h2>{title}</h2>'
                        f'<p class="small">In DSW, open the {title.lower()[:-1]} detail, go to Locales and import the PO file.</p>'
                        f'{"".join(parts)}</section>')

    latest = index['latest']
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DSW Translations</title>
<style>
:root {{ color-scheme: light dark; --accent: #0b6bcb; --muted: #6b7280; --line: #d1d5db; }}
body {{ font: 16px/1.5 system-ui, sans-serif; max-width: 960px; margin: 0 auto; padding: 1.5rem; }}
h1 {{ margin-bottom: 0; }}
.lead {{ color: var(--muted); margin-top: .25rem; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1rem; margin: 1.5rem 0; }}
.card {{ border: 1px solid var(--line); border-radius: 8px; padding: 1rem; }}
.card h2 {{ font-size: 1.05rem; margin: 0 0 .5rem; }}
.card p, .card ol {{ margin: .25rem 0; }}
table {{ width: 100%; border-collapse: collapse; }}
th, td {{ text-align: left; padding: .5rem; border-bottom: 1px solid var(--line); vertical-align: top; }}
thead th {{ font-size: .85rem; color: var(--muted); }}
tbody th {{ font-weight: 600; }}
code {{ font-size: .85em; }}
.bar {{ height: 6px; background: var(--line); border-radius: 3px; overflow: hidden; min-width: 120px; }}
.bar span {{ display: block; height: 100%; background: var(--accent); }}
.cell {{ display: flex; justify-content: space-between; gap: .5rem; font-size: .9rem; }}
.small, footer {{ font-size: .9rem; color: var(--muted); }}
a {{ color: var(--accent); }}
details, section {{ margin-top: 1.5rem; }}
h3 {{ margin: 1.5rem 0 .25rem; font-size: 1.05rem; }}
summary {{ cursor: pointer; font-weight: 600; font-size: 1.2rem; }}
footer {{ margin-top: 3rem; border-top: 1px solid var(--line); padding-top: 1rem; }}
</style>
</head>
<body>
<header>
<h1>DSW Translations</h1>
<p class="lead">Community translations of the Data Stewardship Wizard: its interface and emails, knowledge models and document templates.</p>
</header>

<div class="cards">
<div class="card">
<h2>Use a translation</h2>
<ol>
<li>Download <code>wizard.po</code> (application) or <code>mail.po</code> (emails) below.</li>
<li>In DSW, open Settings → Translations and upload it.</li>
<li>Enable the language. <a href="{GUIDE_URL}">Guide</a></li>
</ol>
</div>
<div class="card">
<h2>Stable links</h2>
<p>Every file has a predictable address:</p>
<p><code>{SITE_URL}/&lt;version&gt;/&lt;code&gt;/wizard.po</code></p>
<p><code>latest/</code> always points to DSW {esc(latest)}. Scripts can read <a href="index.json">index.json</a>.</p>
</div>
<div class="card">
<h2>Help translate</h2>
<p>Translations are made by people like you, one pull request at a time.
Any amount helps, even a few strings.</p>
<p><a href="{REPO_URL}/blob/main/CONTRIBUTING.md">How to contribute</a> ·
<a href="{REPO_URL}/tree/main/glossary">Glossary</a> ·
<a href="{REPO_URL}/issues/new?template=new-language.yml">Start a new language</a> ·
<a href="{DISCORD_URL}">Chat on Discord</a></p>
</div>
</div>

{"".join(sections)}

<footer>
<p>Translations are licensed under <a href="{REPO_URL}/blob/main/LICENSE">CC BY 4.0</a>
and credited to their contributors. Source: <a href="{REPO_URL}">{REPO_URL.removeprefix("https://")}</a>.
Untranslated messages fall back to English in DSW.</p>
</footer>
</body>
</html>
'''


def build_site(root: pathlib.Path, site: pathlib.Path) -> list[str]:
    if site.exists():
        shutil.rmtree(site)
    site.mkdir(parents=True)
    versions, problems = [], []
    for version_dir in find_versions(root):
        version, version_problems = build_version(version_dir, site)
        versions.append(version)
        problems += version_problems
    if not versions:
        return [f'{root}: no version directories (like 5.0/) found']
    latest = versions[0]['version']
    shutil.copytree(site / latest, site / 'latest')
    if (root / 'glossary').is_dir():
        problems += check_glossary(root / 'glossary')
        shutil.copytree(root / 'glossary', site / 'glossary')
    index = {'latest': latest, 'versions': versions}
    for kind, (key, _) in CONTENT_KINDS.items():
        if (root / kind).is_dir():
            index[key], kind_problems = build_content(kind, root / kind, site)
            problems += kind_problems
    (site / 'index.json').write_text(json.dumps(index, indent=2, ensure_ascii=False) + '\n',
                                     encoding='utf-8')
    (site / 'index.html').write_text(render_html(index), encoding='utf-8')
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
