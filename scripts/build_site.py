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
  index.html                   overview for people, plus <version>/index.html and
                               <org>/<id>/<version>/index.html for every version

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
import posixpath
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
            items.append({'id': f'{item_dir.parent.name}:{item_dir.name}', 'path': rel,
                          'latest': versions[0]['version'], 'versions': versions})
    return items, problems

# Home page introduction, formatted in render_page
HERO = '''<div class="hero">
<div class="wrap">
<h1>DSW Translations</h1>
<p class="lead">Community translations of the Data Stewardship Wizard: its interface and emails,
knowledge models and document templates. Free to use, made by people like you.</p>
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
<p>Every file has a predictable address, such as</p>
<p><code>{site}/&lt;version&gt;/&lt;code&gt;/wizard.po</code></p>
<p><code>latest/</code> always points to DSW {latest}. Scripts can read <a href="index.json">index.json</a>.</p>
</div>
<div class="card">
<h2>Help translate</h2>
<p>Any amount helps, even a few strings. AI tools are welcome if you say so.</p>
<p><a href="{REPO_URL}/blob/main/CONTRIBUTING.md">How to contribute</a> ·
<a href="{REPO_URL}/issues/new?template=new-language.yml">Start a new language</a> ·
<a href="{DISCORD_URL}">Chat on Discord</a></p>
</div>
</div>
</div>
</div>

'''


def bar(stats: dict, label: str, path: str, base: str) -> str:
    pct = stats['percent']
    detail = f'{stats["translated"]} translated, {stats["fuzzy"]} need review, {stats["untranslated"]} to do'
    return (f'<td><div class="bar" title="{detail}"><span style="width:{pct}%"></span></div>'
            f'<div class="cell"><span>{pct}%</span>'
            f'<a href="{posixpath.relpath(path, base)}" download aria-label="Download {label} PO file">'
            f'{path.rsplit("/", 1)[1]}</a></div></td>')


def language_cells(loc: dict) -> str:
    esc = html.escape
    return f'<th scope="row">{esc(loc["name"])} <code>{esc(loc["code"])}</code></th>'


def people_cell(loc: dict) -> str:
    return f'<td class="small">{html.escape(", ".join(loc["contributors"])) or "Looking for translators"}</td>'


def pot_links(paths, base: str) -> str:
    return ' and '.join(f'<a href="{posixpath.relpath(p, base)}">{p.rsplit("/", 1)[1]}</a>' for p in paths)


def app_table(version: dict, base: str) -> str:
    """Table of application and email translations; links are relative to the page directory `base`."""
    rows = ''.join(
        f'<tr id="{html.escape(loc["code"])}">' + language_cells(loc)
        + bar(loc['wizard'], f'{loc["name"]} application', loc['wizard']['path'], base)
        + bar(loc['mail'], f'{loc["name"]} email', loc['mail']['path'], base)
        + people_cell(loc) + '</tr>'
        for loc in sorted(version['locales'], key=lambda l: -l['wizard']['percent']))
    return (f'<div class="table-wrap"><table><thead><tr><th scope="col">Language</th>'
            f'<th scope="col">Application</th><th scope="col">Emails</th><th scope="col">Translated by</th>'
            f'</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="small">Starting a new language? Use the templates '
            f'{pot_links(version["pot"].values(), base)}.</p>')


def content_table(version: dict, item: dict, base: str) -> str:
    """Table of one knowledge model or template version; links are relative to `base`."""
    rows = ''.join(
        f'<tr id="{html.escape(loc["code"])}">' + language_cells(loc)
        + bar(loc, f'{loc["name"]} {item["id"]}', loc['path'], base) + people_cell(loc) + '</tr>'
        for loc in sorted(version['locales'], key=lambda l: -l['percent']))
    return (f'<div class="table-wrap"><table><thead><tr><th scope="col">Language</th>'
            f'<th scope="col">Translation</th><th scope="col">Translated by</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>'
            f'<p class="small">Template for new languages: {pot_links([version["pot"]], base)}.</p>')


def version_links(versions: list[dict], href, current: str) -> str:
    """'Versions: 5.1 (latest) · 5.0', linking every version but the one shown."""
    links = []
    for i, v in enumerate(versions):
        label = v['version'] + (' (latest)' if i == 0 else '')
        links.append(f'<strong aria-current="page">{label}</strong>' if v['version'] == current
                     else f'<a href="{href(v["version"])}">{label}</a>')
    return f'<p class="versions">Versions: {" · ".join(links)}</p>'


def import_hint(title: str) -> str:
    return (f'<p class="small">In DSW, open the {title.lower()[:-1]} detail, '
            f'go to Locales and import the PO file.</p>')


def home_body(index: dict) -> str:
    app = index['versions'][0]
    parts = [f'<section id="application"><h2>DSW application</h2>'
             f'<p class="small">The application interface and the emails DSW sends.</p>'
             + version_links(index['versions'], lambda v: f'{v}/', app['version'])
             + app_table(app, '.') + '</section>']
    for kind, (key, title) in CONTENT_KINDS.items():
        if not index.get(key):
            continue
        items = ''.join(
            f'<h3 id="{html.escape(item["id"])}">{html.escape(item["id"])}</h3>'
            + version_links(item['versions'], lambda v, p=item['path']: f'{p}/{v}/', item['latest'])
            + content_table(item['versions'][0], item, '.')
            for item in index[key])
        parts.append(f'<section id="{kind}"><h2>{title}</h2>{import_hint(title)}{items}</section>')
    return ''.join(parts)


def write_pages(index: dict, site: pathlib.Path):
    """index.html, plus one page per DSW version and per knowledge model or template version."""
    (site / 'index.html').write_text(render_page(index, home_body(index)), encoding='utf-8')
    for version in index['versions']:
        v = version['version']
        body = (f'<section><p class="small"><a href="../">All translations</a></p>'
                f'<h1>DSW {v}</h1><p class="small">Application interface and emails.</p>'
                + version_links(index['versions'], lambda x: f'../{x}/', v)
                + app_table(version, v) + '</section>')
        (site / v / 'index.html').write_text(render_page(index, body, f'DSW {v}', '../'), encoding='utf-8')
    for kind, (key, title) in CONTENT_KINDS.items():
        for item in index.get(key, []):
            root = '../' * (item['path'].count('/') + 2)
            for version in item['versions']:
                v = version['version']
                body = (f'<section><p class="small"><a href="{root}">All translations</a> · '
                        f'<a href="{root}#{kind}">{title}</a></p>'
                        f'<h1>{html.escape(item["id"])} {v}</h1>{import_hint(title)}'
                        + version_links(item['versions'], lambda x: f'../{x}/', v)
                        + content_table(version, item, f'{item["path"]}/{v}') + '</section>')
                (site / item['path'] / v / 'index.html').write_text(
                    render_page(index, body, f'{item["id"]} {v}', root), encoding='utf-8')


def render_page(index: dict, body: str, title: str = '', root: str = '') -> str:
    """The page shell in the DSW style; the home page (no title) also gets the hero."""
    esc = html.escape
    latest = index['latest']
    # The DSW logo with its lettering in currentColor, so it follows the light and dark themes
    logo = ('<svg viewBox="0 0 684 188" role="img" aria-label="DSW" xmlns="http://www.w3.org/2000/svg">'
            '<path fill="#F15A24" d="m184.5 139.62-16.8-29.78-30.12-8.84 23.2-3.4-21.7-38.46-21.81-12 21 3.5 45.83 7-68.46-55.3c-3.38-3.28-8.4-1.8-10.16 3l-17.6 67.44 24.47 4.12-27.1 6-15.14 58 45 6.38-50.760 8.13-63.46 31.83s41.71-1.89 55.9-3.87c53.74-7.53 93.22-8.29 147-16.61 9.41-1.46 45.88-25.28 45.88-25.28l-65.17-1.86z"/>'
            '<g fill="currentColor">'
            '<path d="m390.18 92.59c0 21.627-6.1301 38.19-18.39 49.69s-29.97 17.25-53.13 17.25h-37.05v-131.37h41.08c21.333 0 37.923 5.6667 49.77 17s17.753 27.143 17.72 47.43zm-28.82 0.72c0-28.207-12.413-42.313-37.240-42.32h-14.77v85.54h11.91c26.733 0 40.1-14.407 40.1-43.22z"/>'
            '<path d="m490.16 123.05c0 11.86-4.2502 21.193-12.75 28s-20.33 10.22-35.49 10.24c-14 0-26.353-2.6367-37.06-7.91v-25.83c7.2434 3.3654 14.74 6.1573 22.42 8.35 5.4656 1.5281 11.105 2.3448 16.78 2.43 6.0867 0 10.753-1.17 14-3.51s4.8933-5.8133 4.94-10.42c0.034179-2.4607-0.71915-4.8678-2.15-6.87-1.7383-2.2963-3.8757-4.2609-6.31-5.8-2.7667-1.86-8.4333-4.8267-17-8.9-8-3.7733-14-7.3967-18-10.87-3.925-3.3974-7.1633-7.5149-9.54-12.13-2.4821-5.0216-3.7105-10.57-3.58-16.17 0-11.62 3.9233-20.757 11.77-27.41s18.693-9.9867 32.54-10.001c6.5667-0.026834 13.11 0.78644 19.470 2.4207 6.6213 1.7795 13.097 4.0628 19.37 6.83l-8.95 21.66c-5.6248-2.4054-11.413-4.4104-17.32-6-4.4029-1.1202-8.9269-1.6945-13.47-1.71-5.2467 0-9.2733 1.23-12.08 3.69-2.7854 2.4011-4.3333 5.9346-4.21 9.61-0.052968 2.2578 0.53658 4.4843 1.7 6.42 1.4272 2.1198 3.2714 3.9265 5.42 5.31 2.4733 1.7 8.3367 4.77 17.59 9.21 12.233 5.8733 20.617 11.757 25.15 17.65 4.5333 5.8933 6.7867 13.13 6.7602 21.71z"/>'
            '<path d="m650.13 159.53h-31.6l-17.72-69c-0.66667-2.4533-1.7867-7.53-3.36-15.23s-2.4833-12.867-2.73-15.5c-0.36 3.24-1.2533 8.4367-2.68 15.59s-2.5333 12.26-3.32 15.32l-17.63 68.83h-31.51l-33.38-131.38h27.3l16.74 71.71c2.92 13.24 5.0367 24.71 6.35 34.41 0.36-3.4067 1.18-8.69 2.46-15.85s2.49-12.717 3.63-16.67l19.060-73.6h26.26l19 73.6c0.84 3.2933 1.8867 8.3233 3.14 15.09s2.2067 12.577 2.86 17.43c0.6-4.6667 1.5567-10.49 2.87-17.47s2.5067-12.627 3.58-16.94l16.64-71.71h27.3l-33.26 131.37z"/>'
            '</g></svg>')
    nav = ''.join(f'<a href="{root}#{kind}">{kind_title}</a>'
                  for kind, (key, kind_title) in CONTENT_KINDS.items() if index.get(key))
    hero = '' if title else HERO.format(REPO_URL=REPO_URL, GUIDE_URL=GUIDE_URL, DISCORD_URL=DISCORD_URL,
                                          latest=esc(latest), site=SITE_URL.removeprefix('https://'))
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title) + ' · ' if title else ''}DSW Translations</title>
<meta name="description" content="Community translations of the Data Stewardship Wizard: interface, emails, knowledge models and document templates.">
<link rel="icon" href="https://ds-wizard.org/static/icons/favicon-32x32.png">
<script>
// Apply a saved theme before the page paints; without one, the system setting decides
// localStorage can be unavailable (private modes, file previews): then the choice is just not kept
let saved = null;
try {{ saved = localStorage.getItem('theme'); }} catch (e) {{}}
if (saved) document.documentElement.dataset.theme = saved;
function toggleTheme() {{
  const root = document.documentElement;
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  root.dataset.theme = dark ? 'light' : 'dark';
  try {{ localStorage.setItem('theme', root.dataset.theme); }} catch (e) {{}}
}}
</script>
<style>
:root {{
  color-scheme: light;
  --brand: #F15A24; --link: #C2410C; --text: #4D4948; --muted: #6F6B6A;
  --bg: #FFFFFF; --band: #F4F4F4; --card: #FFFFFF; --line: #E2E0DF; --track: #EFEFEF;
  --header: rgba(255, 255, 255, .95); --code: #EFEFEF;
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    color-scheme: dark;
    --link: #F7854F; --text: #ECE9E7; --muted: #A8A3A0;
    --bg: #1C1A19; --band: #24211F; --card: #2B2826; --line: #3A3634; --track: #3A3634;
    --header: rgba(28, 26, 25, .95); --code: #3A3634;
  }}
}}
:root[data-theme="dark"] {{
  color-scheme: dark;
  --link: #F7854F; --text: #ECE9E7; --muted: #A8A3A0;
  --bg: #1C1A19; --band: #24211F; --card: #2B2826; --line: #3A3634; --track: #3A3634;
  --header: rgba(28, 26, 25, .95); --code: #3A3634;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 16px/1.7 "Open Sans", system-ui, sans-serif; color: var(--text); background: var(--bg); }}
a {{ color: var(--link); }}
a:hover {{ text-decoration: none; }}
:focus-visible {{ outline: 2px solid var(--brand); outline-offset: 2px; }}
code {{ font-size: .85em; background: var(--code); padding: .1em .35em; border-radius: 3px; }}
.wrap {{ max-width: 1100px; margin: 0 auto; padding: 0 1rem; }}
.topbar {{ position: sticky; top: 0; z-index: 1; background: var(--header); border-bottom: 1px solid var(--line); backdrop-filter: blur(6px); }}
.topbar .wrap {{ display: flex; align-items: center; gap: 1.5rem; min-height: 64px; flex-wrap: wrap; }}
.brand {{ display: flex; align-items: center; gap: .6rem; color: var(--text); text-decoration: none; font-weight: 600; }}
.brand svg {{ height: 28px; width: auto; }}
.brand span {{ border-left: 1px solid var(--line); padding-left: .6rem; }}
.topbar nav {{ display: flex; gap: 1.25rem; margin-left: auto; align-items: center; flex-wrap: wrap; }}
.topbar nav a {{ color: var(--text); font-weight: 600; text-decoration: none; }}
.topbar nav a:hover {{ color: var(--brand); }}
.button {{ display: inline-block; background: var(--brand); color: #FFFFFF !important; font-weight: 700;
  font-size: 1.2rem; padding: .45rem 1.25rem; border-radius: 5px; text-decoration: none; }}
.button:hover {{ filter: brightness(.92); }}
.theme {{ background: none; border: 1px solid var(--line); border-radius: 5px; color: var(--text);
  width: 2.5rem; height: 2.5rem; font-size: 1.1rem; cursor: pointer; }}
.hero {{ background: var(--band); padding: 3rem 0; }}
.hero h1 {{ font-size: clamp(2rem, 5vw, 3rem); line-height: 1.2; margin: 0 0 1rem; }}
.hero .lead {{ font-size: 1.1rem; max-width: 46rem; margin: 0 0 2rem; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem; }}
.card {{ background: var(--card); border-radius: 5px; padding: 1.25rem; }}
.card h2 {{ font-size: 1.1rem; margin: 0 0 .5rem; }}
.card p, .card ol {{ margin: .4rem 0; }}
.card ol {{ padding-left: 1.2rem; }}
main section {{ padding: 2.5rem 0 1rem; }}
main h2 {{ font-size: 1.5rem; margin: 0 0 .5rem; }}
h3 {{ font-size: 1.1rem; margin: 1.75rem 0 .5rem; }}
.table-wrap {{ overflow-x: auto; }}
table {{ width: 100%; border-collapse: collapse; }}
th, td {{ text-align: left; padding: .65rem .5rem; border-bottom: 1px solid var(--line); vertical-align: top; }}
thead th {{ font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }}
tbody th {{ font-weight: 600; white-space: nowrap; }}
tbody tr:hover {{ background: var(--band); }}
.bar {{ height: 6px; background: var(--track); border-radius: 3px; overflow: hidden; min-width: 120px; margin-top: .5rem; }}
.bar span {{ display: block; height: 100%; background: var(--brand); }}
.cell {{ display: flex; justify-content: space-between; gap: .75rem; font-size: .9rem; }}
.small {{ font-size: .9rem; color: var(--muted); }}
main h1 {{ font-size: 2rem; line-height: 1.2; margin: .25rem 0 .5rem; }}
.versions {{ margin: .5rem 0 1rem; }}
footer {{ background: var(--band); margin-top: 3rem; padding: 2rem 0; font-size: .9rem; color: var(--muted); }}
@media (max-width: 720px) {{ .topbar {{ position: static; }} .topbar nav {{ margin-left: 0; gap: .75rem 1rem; }} .hero {{ padding: 2rem 0; }} }}
</style>
</head>
<body>
<header class="topbar">
<div class="wrap">
<a class="brand" href="{root or './'}">{logo}<span>Translations</span></a>
<nav aria-label="Main">
<a href="{root}#application">Application</a>
{nav}
<a href="{REPO_URL}/tree/main/glossary">Glossary</a>
<a href="{REPO_URL}">GitHub</a>
<a class="button" href="{REPO_URL}/blob/main/CONTRIBUTING.md">Help translate</a>
<button class="theme" type="button" onclick="toggleTheme()" aria-label="Switch between light and dark mode" title="Light or dark mode">◐</button>
</nav>
</div>
</header>

{hero}<main class="wrap">
{body}
</main>

<footer>
<div class="wrap">
<p>Translations are licensed under <a href="{REPO_URL}/blob/main/LICENSE">CC BY 4.0</a>
and credited to their contributors. Untranslated messages fall back to English in DSW.
Source: <a href="{REPO_URL}">{REPO_URL.removeprefix("https://")}</a> ·
<a href="https://ds-wizard.org">ds-wizard.org</a></p>
</div>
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
    write_pages(index, site)
    # latest/ copies are made after the pages, so they carry a page too
    shutil.copytree(site / latest, site / 'latest')
    for kind, (key, _) in CONTENT_KINDS.items():
        for item in index.get(key, []):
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
