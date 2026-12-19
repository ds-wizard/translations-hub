# DSW Translations Hub

*Community translations of the [Data Stewardship Wizard](https://ds-wizard.org): its interface and emails, knowledge models and document templates*

[![Check and Publish](https://github.com/ds-wizard/translations-hub/actions/workflows/site.yml/badge.svg)](https://github.com/ds-wizard/translations-hub/actions/workflows/site.yml)
[![LICENSE](https://img.shields.io/github/license/ds-wizard/translations-hub)](LICENSE)

**Browse and download translations: <https://ds-wizard.org/translations-hub/>**

## Get a translation

Since DSW 5.0, a translation is a gettext PO file. For DSW itself there are two
kinds, and they cannot be swapped:

| File        | What it translates           | Upload in DSW under                   |
|-------------|------------------------------|---------------------------------------|
| `wizard.po` | the application interface    | Settings → Translations → Application |
| `mail.po`   | the emails DSW sends         | Settings → Translations → Emails      |

Each file has a stable address:

```
https://ds-wizard.org/translations-hub/<version>/<code>/wizard.po
https://ds-wizard.org/translations-hub/<version>/<code>/mail.po
https://ds-wizard.org/translations-hub/latest/<code>/wizard.po
```

`<version>` is the DSW minor version (such as `5.0`) and `<code>` the language code
(such as `cs` or `pt-BR`). `latest` points to the newest version. For example:

```bash
curl -O https://ds-wizard.org/translations-hub/5.0/de/wizard.po
```

The files are ready to upload as they are.
[`index.json`](https://ds-wizard.org/translations-hub/index.json) lists every
version, language, file and how complete it is, for scripts and tools.

After uploading, enable the language in DSW. Messages that are not translated yet
are shown in English. See the
[DSW guide](https://guide.ds-wizard.org/en/latest/application/administration/settings/translations/index.html)
for details.

### Knowledge models and document templates

Knowledge models and document templates have their own translations (locales),
one PO file per language and per exact version, named after the DSW package
coordinates `<id>:<version>`. The ID is used whole, with all its dots, such as `dsw.root`:

```
https://ds-wizard.org/translations-hub/knowledge-models/<id>/<version>/<code>.po
https://ds-wizard.org/translations-hub/templates/<id>/<version>/<code>.po
https://ds-wizard.org/translations-hub/knowledge-models/<id>/latest/<code>.po
```

For example, `knowledge-models/dsw.root/2.8.1/zh-Hant.po` translates the
`dsw.root:2.8.1` knowledge model. Import it in DSW from the knowledge model (or
document template) detail, on the *Locales* tab, giving the language name.
A locale translates the questionnaire content or the generated documents; it
does not need the DSW interface in that language, and the other way round.

## Help translate

Every translation here was made by volunteers, and every bit helps: a whole
language, a few missing strings or a fix for a wording that feels wrong. You do not
need to be a developer. Read [CONTRIBUTING.md](CONTRIBUTING.md) to get started, or
just [open an issue](https://github.com/ds-wizard/translations-hub/issues/new/choose)
and we will help you along.

Contributors are credited in their PO files and on the site, in the details of each language. AI tools may
help, as long as the pull request says so ([AGENTS.md](AGENTS.md)). A shared
[glossary](glossary/) keeps terms consistent. Come and say hello on
[Discord](https://discord.gg/MW3H9tdMcT).

## Repository structure

```
<version>/              one directory per DSW minor version, e.g. 5.0/
  wizard.pot            message template for the application
  mail.pot              message template for emails
  <code>/               one directory per language, named by its code, e.g. cs, pt-BR
    wizard.po           application translation
    mail.po             email translation
knowledge-models/<id>/
  about.ini             name, description and links shown on the site
  <version>/
    messages.pot        message template exported from DSW
    <code>.po           one translation per language, e.g. cs.po, zh-Hant.po
templates/<id>/         the same; without a version it is listed as waiting for translators
contributors.csv        ORCID, GitHub and homepage of the people credited in PO files
glossary/               shared terms and their agreed translations
scripts/
  build_site.py         checks every translation and builds the site
  pages.py              the HTML pages
assets/                 styles, script, font and pictures of the site
AGENTS.md               instructions for AI agents (CLAUDE.md points here)
```

The PO files are the only per-language files: their header holds the language
code (`Language`), its display name (`X-Display-Name`) and what it translates
(`Project-Id-Version`: the DSW message set or the package coordinates), and their
comments credit the translators. The site
publishes them unchanged, so a file in this repository is exactly what you
download.

## History

This repository replaces [wizard-locales](https://github.com/ds-wizard/wizard-locales)
and [dsw-root-locales](https://github.com/ds-wizard/dsw-root-locales), and the Weblate
service at localize.ds-wizard.org, from DSW 5.0 on. Translations for
older versions, their history, the 5.0 drafts of Catalan, Greek, Portuguese,
Brazilian Portuguese and Spanish, and the Brazilian Portuguese draft of `dsw.root`
stay in those archived repositories; any of them can
come back through a [new language issue](https://github.com/ds-wizard/translations-hub/issues/new?template=new-language.yml).

## Licence

All translations are licensed under the
[Creative Commons Attribution 4.0 (CC BY 4.0)](LICENSE).
The site also uses the Open Sans font (Apache License 2.0) and an illustration from
[unDraw](https://undraw.co/license), both in `assets/`.
