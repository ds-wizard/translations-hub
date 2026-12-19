"""The HTML pages of the site, rendered from the data build_site.py collects.

  index.html                           what this is, the categories, how to contribute
  application/                         every DSW version with its languages
  <version>/                           one DSW version
  knowledge-models/, templates/        list of knowledge models or document templates
  <kind>/<id>/                         about one of them, and its languages per version
  <kind>/<id>/<version>/               one version
  glossary/                            terms and their translations

Links are relative (`root` is the way back to the top), so the site works in any directory.
Styles and scripts are in assets/.
"""
import html
import pathlib

REPO_URL = 'https://github.com/ds-wizard/translations-hub'
SITE_URL = 'https://ds-wizard.org/translations-hub'
REGISTRY_URL = 'https://registry.ds-wizard.org'
DISCORD_URL = 'https://discord.gg/MW3H9tdMcT'
GUIDE_URL = ('https://guide.ds-wizard.org/en/latest/application/administration/'
             'settings/translations/index.html')
CONTRIBUTE_URL = f'{REPO_URL}/blob/main/CONTRIBUTING.md'
NEW_LANGUAGE_URL = f'{REPO_URL}/issues/new?template=new-language.yml'
OLD_LOCALES_URL = 'https://github.com/ds-wizard/wizard-locales'
FEEDBACK_URL = f'{REPO_URL}/issues/new?template=translation-feedback.yml'

# Directory in the repository and on the site -> index.json key, texts, path in the DSW Registry
CONTENT_KINDS = {
    'knowledge-models': {
        'key': 'knowledgeModels', 'title': 'Knowledge Models', 'one': 'knowledge model',
        'registry': 'knowledge-models',
        'lead': 'Chapters, questions, answers and advice that people see when they fill in a project.',
    },
    'templates': {
        'key': 'documentTemplates', 'title': 'Document Templates', 'one': 'document template',
        'registry': 'document-templates',
        'lead': 'Headings and fixed texts of the documents that DSW generates from a project.',
    },
}
LOGO = (pathlib.Path(__file__).resolve().parent.parent / 'assets' / 'logo.svg').read_text(encoding='utf-8')
esc = html.escape


def plural(count: int, noun: str) -> str:
    return f'{count} {noun}{"" if count == 1 else "s"}'


def link(url: str, text: str, css: str = '') -> str:
    return f'<a href="{esc(url)}"{f" class={chr(34)}{css}{chr(34)}" if css else ""}>{esc(text)}</a>'


def person(who: dict) -> str:
    """Name of a contributor with the links they have."""
    links = ''
    for key, label, base in (('orcid', 'ORCID', 'https://orcid.org/'), ('github', 'GitHub', 'https://github.com/'),
                             ('homepage', 'Homepage', '')):
        if key in who:
            text = who[key].split('://')[-1].rstrip('/')
            links += (f'<a class="{key}" href="{esc(base + who[key])}" title="{label}" '
                      f'aria-label="{label} of {esc(who["name"])}: {esc(text)}">{esc(text)}</a>')
    return f'<li><span>{esc(who["name"])}</span>{links}</li>'


def progress(stats: dict, root: str, label: str) -> str:
    """Table cell with the share of translated messages and the download."""
    pct = stats['percent']
    return (f'<td><div class="progress"><span class="bar" aria-hidden="true"><span style="width:{pct}%"></span></span>'
            f'<span class="pct">{pct}%</span>'
            f'<a href="{root}{esc(stats["path"])}" download aria-label="Download {esc(label)}">'
            f'{esc(stats["path"].rsplit("/", 1)[1])}</a></div></td>')


def language_table(version: dict, root: str) -> str:
    """Languages of one version; message counts and translators are in a row opened on demand."""
    app = 'pot' in version and isinstance(version['pot'], dict)
    parts = (('wizard', 'Application'), ('mail', 'Emails')) if app else ((None, 'Translation'),)
    columns = len(parts) + 2
    rows = []
    for loc in sorted(version['locales'], key=lambda x: -(x[parts[0][0]] if app else x)['percent']):
        row_id = f'{version["version"]}-{loc["code"]}'
        files = [(title, loc[key] if key else loc) for key, title in parts]
        counts = ''.join(
            f'<div><dt>{title}</dt><dd>{s["translated"]} translated, {s["fuzzy"]} to review, '
            f'{s["untranslated"]} untranslated</dd></div>' for title, s in files)
        people = ''.join(person(who) for who in loc['contributors'])
        people = f'<ul class="people">{people}</ul>' if people else 'Nobody yet'
        rows.append(
            f'<tr id="{esc(row_id)}"><th scope="row">{esc(loc["name"])} <code>{esc(loc["code"])}</code></th>'
            + ''.join(progress(s, root, f'{loc["name"]}, {title.lower()}, {version["version"]}')
                      for title, s in files)
            + f'<td class="more"><button type="button" aria-expanded="false" '
              f'aria-controls="{esc(row_id)}-details" aria-label="Details for {esc(loc["name"])}">Details</button></td></tr>'
            f'<tr class="details" id="{esc(row_id)}-details" hidden><td colspan="{columns}"><dl>{counts}'
            f'<div><dt>Translators</dt><dd>{people}</dd></div></dl></td></tr>')
    pots = version['pot'].values() if app else [version['pot']]
    templates = ' and '.join(link(root + p, p.rsplit('/', 1)[1]) for p in pots)
    if rows:
        head = ''.join(f'<th scope="col">{title}</th>' for _, title in parts)
        table = (f'<div class="table-wrap"><table class="languages"><thead><tr><th scope="col">Language</th>{head}'
                 f'<td></td></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    else:
        table = '<p>No translations of this version yet.</p>'
    return f'{table}<p class="small">Starting a new language? Use {templates}.</p>'


def version_sections(versions: list[dict], root: str, path: str, prefix: str = '', registry: str = '') -> str:
    """Every version as a collapsible section, the latest one open."""
    sections = []
    for i, version in enumerate(versions):
        v = version['version']
        links = link(f'{root}{path}{v}/', 'Page of this version')
        if registry:
            links += ' · ' + link(f'{registry}:{v}', 'In DSW Registry')
        sections.append(
            f'<details class="version" id="v{v}"{" open" if i == 0 else ""}><summary><h2>{prefix}{v}</h2>'
            + ('<span class="badge">Latest</span>' if i == 0 else '')
            + f'<span class="small">{plural(len(version["locales"]), "language")}</span></summary>'
            f'<p class="small">{links}</p>{language_table(version, root)}</details>')
    return ''.join(sections)


def version_links(versions: list[dict], current: str) -> str:
    links = []
    for i, version in enumerate(versions):
        v = version['version']
        label = v + (' (latest)' if i == 0 else '')
        links.append(f'<strong aria-current="page">{label}</strong>' if v == current else link(f'../{v}/', label))
    return f'<p>Versions: {" · ".join(links)}</p>'


def import_hint(info: dict) -> str:
    return (f'<h2>How to use a translation</h2><p>Download the PO file for your exact version. In DSW, open the '
            f'{info["one"]} detail, go to <strong>Locales</strong> and import the file.</p>')


def item_card(item: dict, root: str) -> str:
    locales = item['versions'][0]['locales'] if item['versions'] else []
    if locales:
        chips = ''.join(f'<span>{esc(loc["name"])}</span>' for loc in locales)
        status = (f'<p class="small">Latest version {item["latest"]} · {plural(len(item["versions"]), "version")}</p>'
                  f'<p class="chips">{chips}</p>')
    else:
        status = '<p class="small">Waiting for its first translation</p>'
    return (f'<li class="card"><h2><a href="{root}{item["path"]}/">{esc(item["name"])}</a></h2>'
            f'<p><code>{esc(item["id"])}</code></p><p>{esc(item["description"])}</p>{status}</li>')


def home(index: dict, glossary: list[dict]) -> str:
    def status(count: int, noun: str, codes: set) -> str:
        return f'{plural(count, noun)} · {plural(len(codes), "language")}'

    versions = index['versions']
    cards = [('application/', 'Application', 'The DSW interface and the emails it sends.',
              status(len(versions), 'version', {loc['code'] for v in versions for loc in v['locales']}))]
    for kind, info in CONTENT_KINDS.items():
        items = index[info['key']]
        codes = {loc['code'] for item in items for v in item['versions'] for loc in v['locales']}
        cards.append((f'{kind}/', info['title'], info['lead'], status(len(items), info['one'].split()[-1], codes)))
    cards.append(('glossary/', 'Glossary', 'Agreed translations of DSW terms, so every text uses the same words.',
                  status(len(glossary), 'term', {code for term in glossary for code in term['translations']})))
    grid = ''.join(f'<li class="card"><h3><a href="{url}">{title}</a></h3><p>{text}</p><p class="small">{numbers}</p></li>'
                   for url, title, text, numbers in cards)
    return f'''<section><h2>What you can find here</h2>
<p>Every translation is a PO file that you import into your own DSW (5.0 or newer) as it is.
Messages that are not translated yet are shown in English.</p>
<ul class="cards">{grid}</ul></section>
<section id="contribute"><h2>How to contribute</h2>
<p>You need to know the language and the basics of DSW, not how to program. A few messages are already a help.</p>
<ol class="steps">
<li><h3>Choose what to translate</h3><p>Open a category above and find your language.
If it is missing, <a href="{NEW_LANGUAGE_URL}">ask for a new language</a> and we will set it up with you.</p></li>
<li><h3>Translate the PO file</h3><p>Use an editor such as <a href="https://poedit.net/">Poedit</a> and keep to the
<a href="glossary/">glossary</a>. AI tools are welcome if you say that you used them.</p></li>
<li><h3>Open a pull request</h3><p>Send the file on GitHub. It is checked automatically, a maintainer reviews it,
and once merged it is published here with your name.</p></li>
</ol>
<p><a class="button" href="{CONTRIBUTE_URL}">Read the contributing guide</a></p>
<p>Found a wrong or awkward translation? <a href="{FEEDBACK_URL}">Report it</a>. Questions are welcome
on <a href="{DISCORD_URL}">Discord</a>.</p></section>'''


def application(index: dict, root: str) -> str:
    site = SITE_URL.removeprefix('https://')
    return (version_sections(index['versions'], root, '', 'DSW ')
            + f'''<section><h2>How to use a translation</h2>
<ol><li>Download <code>wizard.po</code> for the interface or <code>mail.po</code> for emails.</li>
<li>In DSW, open <strong>Settings → Translations</strong> and upload the file.</li>
<li>Enable the language. The <a href="{GUIDE_URL}">DSW guide</a> has the details.</li></ol>
<h2>Stable addresses</h2>
<p>Files keep their address, so you can download them with a script:</p>
<p><code>{site}/&lt;version&gt;/&lt;code&gt;/wizard.po</code></p>
<p>Use <code>latest</code> as the version to always get the newest one (now {index["latest"]}).
All files are listed in <a href="{root}index.json">index.json</a>.</p>
<h2>Older than DSW 5.0</h2>
<p>Translations for DSW 4.24 to 4.35 use another format and stay in the
<a href="{OLD_LOCALES_URL}">wizard-locales</a> repository, with a branch for each version.</p></section>''')


def glossary_page(glossary: list[dict], names: dict[str, str]) -> str:
    if not glossary:
        return '<p>No terms yet.</p>'
    codes = sorted({code for term in glossary for code in term['translations']})
    options = ''.join(f'<option value="{esc(c)}">{esc(names.get(c, c))}</option>' for c in codes)
    head = ''.join(f'<th scope="col" data-lang="{esc(c)}">{esc(names.get(c, c))}</th>' for c in codes)
    rows = []
    for term in sorted(glossary, key=lambda t: t['term'].lower()):
        cells = ''
        for code in codes:
            text, note = term['translations'].get(code, ('', ''))
            cells += (f'<td data-lang="{esc(code)}" lang="{esc(code)}">'
                      + (esc(text) if text else '<span class="small" lang="en">Not agreed yet</span>')
                      + (f'<br><span class="small">{esc(note)}</span>' if note else '') + '</td>')
        rows.append(f'<tr><th scope="row">{esc(term["term"])}</th><td>{esc(term["definition"])}</td>{cells}</tr>')
    files = ' · '.join(link(f'{c}.csv', f'{c}.csv') for c in ['terms', *codes])
    return (f'<div class="filters" hidden><label>Language <select id="glossary-language">'
            f'<option value="">All languages</option>{options}</select></label>'
            f'<label>Find a term <input id="glossary-search" type="search"></label></div>'
            f'<div class="table-wrap"><table id="glossary"><thead><tr><th scope="col">Term</th>'
            f'<th scope="col">Meaning</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            f'<p id="glossary-empty" role="status" hidden>No term matches.</p>'
            f'<p class="small">Download: {files}</p>'
            f'<p>Is a term missing or wrong? <a href="{REPO_URL}/blob/main/glossary/README.md">Change the glossary</a>.</p>')


def write_pages(index: dict, glossary: list[dict], site: pathlib.Path):
    def write(path: str, title: str, body: str, lead: str = '', crumbs=(), links: str = ''):
        """Write <path>/index.html; `crumbs` are the (path, title) pages above it."""
        root = '../' * path.count('/')
        trail = ''.join(f'<li><a href="{root + p or "./"}">{esc(t)}</a></li>' for p, t in crumbs)
        trail = f'<nav aria-label="Breadcrumb"><ol class="crumbs">{trail}</ol></nav>' if trail else ''
        band = f'{trail}<h1>{esc(title)}</h1>{f"<p class={chr(34)}lead{chr(34)}>{lead}</p>" if lead else ""}{links}'
        out = site / path / 'index.html'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(shell(path, title, band, body, root), encoding='utf-8')

    top = ('', 'Translations')
    write('', 'DSW Translations', home(index, glossary),
          'Community translations of the <a href="https://ds-wizard.org">Data Stewardship Wizard</a>: '
          'its interface and emails, knowledge models and document templates. Free to use, made by people like you.',
          links=f'<p><a class="button" href="#contribute">Help translate</a> '
                f'<a class="button plain" href="application/">Get a translation</a></p>')
    write('application/', 'Application', application(index, '../'),
          'The DSW interface and the emails it sends, for every DSW version since 5.0.', [top])
    for version in index['versions']:
        v = version['version']
        write(f'{v}/', f'DSW {v}', version_links(index['versions'], v) + language_table(version, '../'),
              'Application interface and emails.', [top, ('application/', 'Application')])
    for kind, info in CONTENT_KINDS.items():
        items = index[info['key']]
        cards = ''.join(item_card(item, '../') for item in items)
        write(f'{kind}/', info['title'],
              (f'<ul class="cards">{cards}</ul>' if items else f'<p>No {info["one"]}s are here yet.</p>')
              + import_hint(info), info['lead'], [top])
        for item in items:
            path, above = item['path'] + '/', [top, (f'{kind}/', info['title'])]
            root = '../' * path.count('/')
            registry = f'{REGISTRY_URL}/{info["registry"]}/{item["id"]}'
            buttons = ''.join(link(url, label, 'button plain') + ' ' for label, url in item['links'].items())
            body = version_sections(item['versions'], root, path, registry=registry) or (
                f'<section><h2>Waiting for its first translation</h2><p>Would you like to see this {info["one"]} in '
                f'your language? <a href="{NEW_LANGUAGE_URL}">Tell us which one</a> and we will prepare the files for you.'
                f'</p></section>')
            write(path, item['name'], body + import_hint(info), esc(item['description']), above,
                  f'<p><code>{esc(item["id"])}</code></p><p>{buttons}</p>')
            for version in item['versions']:
                v = version['version']
                write(f'{path}{v}/', f'{item["name"]} {v}',
                      version_links(item['versions'], v) + language_table(version, root + '../') + import_hint(info),
                      esc(item['description']), [*above, (path, item['name'])],
                      f'<p><code>{esc(item["id"])}:{v}</code></p>'
                      f'<p>{link(f"{registry}:{v}", "DSW Registry", "button plain")}</p>')
    names = {loc['code']: loc['name'] for version in reversed(index['versions']) for loc in version['locales']}
    write('glossary/', 'Glossary', glossary_page(glossary, names),
          'DSW terms, what they mean and how we agreed to translate them.', [top])


def shell(path: str, title: str, band: str, body: str, root: str) -> str:
    """The page frame in the style of ds-wizard.org."""
    sections = [('application/', 'Application'), *((f'{k}/', i['title']) for k, i in CONTENT_KINDS.items()),
                ('glossary/', 'Glossary')]
    nav = ''.join(f'<a href="{root}{p}"{" aria-current=" + chr(34) + "true" + chr(34) if path.startswith(p) else ""}>{t}</a>'
                  for p, t in sections)
    full_title = title if not path else f'{title} · DSW Translations'
    art = '' if path else '<img src="assets/translate.svg" alt="" width="390" height="280">'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="Community translations of the Data Stewardship Wizard: interface, emails, knowledge models and document templates.">
<link rel="icon" href="{root}assets/favicon.png">
<link rel="stylesheet" href="{root}assets/style.css">
<noscript><style>tr.details[hidden] {{ display: table-row; }} .more, .theme {{ display: none; }}</style></noscript>
<script src="{root}assets/site.js"></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="topbar"><div class="wrap">
<a class="brand" href="{root or './'}">{LOGO}<span>Translations</span></a>
<nav aria-label="Main">{nav}</nav>
<a class="button" href="{root}#contribute">Help translate</a>
<button class="theme" type="button" aria-label="Switch between light and dark mode" title="Light or dark mode">◐</button>
</div></header>
<div class="band"><div class="wrap"><div>{band}</div>{art}</div></div>
<main class="wrap" id="main">
{body}
</main>
<footer><div class="wrap">
<div><h2>Translations</h2>{nav}<a href="{OLD_LOCALES_URL}">Before DSW 5.0</a></div>
<div><h2>Contribute</h2><a href="{CONTRIBUTE_URL}">Contributing Guide</a><a href="{NEW_LANGUAGE_URL}">New Language</a>
<a href="{FEEDBACK_URL}">Translation Feedback</a><a href="{REPO_URL}">GitHub</a></div>
<div><h2>DSW</h2><a href="https://ds-wizard.org">DSW Website</a><a href="{REGISTRY_URL}">DSW Registry</a>
<a href="https://guide.ds-wizard.org">User Guide</a><a href="{DISCORD_URL}">Discord</a></div>
<p>Translations are licensed under <a href="{REPO_URL}/blob/main/LICENSE">CC BY 4.0</a> and credited to their contributors.</p>
</div></footer>
</body>
</html>
'''
