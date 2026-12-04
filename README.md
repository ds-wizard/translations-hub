# DSW Translations Hub

*Community translations of the [Data Stewardship Wizard](https://ds-wizard.org) interface and emails*

[![Check and Publish](https://github.com/ds-wizard/translations-hub/actions/workflows/site.yml/badge.svg)](https://github.com/ds-wizard/translations-hub/actions/workflows/site.yml)
[![LICENSE](https://img.shields.io/github/license/ds-wizard/translations-hub)](LICENSE)

**Browse and download translations: <https://ds-wizard.github.io/translations-hub/>**

## Get a translation

Since DSW 5.0, a translation is a gettext PO file. There are two kinds, and they
cannot be swapped:

| File        | What it translates           | Upload in DSW under                   |
|-------------|------------------------------|---------------------------------------|
| `wizard.po` | the application interface    | Settings → Translations → Application |
| `mail.po`   | the emails DSW sends         | Settings → Translations → Emails      |

Each file has a stable address:

```
https://ds-wizard.github.io/translations-hub/<version>/<code>/wizard.po
https://ds-wizard.github.io/translations-hub/<version>/<code>/mail.po
https://ds-wizard.github.io/translations-hub/latest/<code>/wizard.po
```

`<version>` is the DSW minor version (such as `5.0`) and `<code>` the language code
(such as `cs` or `pt-BR`). `latest` points to the newest version. For example:

```bash
curl -O https://ds-wizard.github.io/translations-hub/5.0/de/wizard.po
```

The files on the site are ready to upload: their headers are filled in for you.
[`index.json`](https://ds-wizard.github.io/translations-hub/index.json) lists every
version, language, file and how complete it is, for scripts and tools.

After uploading, enable the language in DSW. Messages that are not translated yet
are shown in English. See the
[DSW guide](https://guide.ds-wizard.org/en/latest/application/administration/settings/translations/index.html)
for details.

## Help translate

Every translation here was made by volunteers, and every bit helps: a whole
language, a few missing strings or a fix for a wording that feels wrong. You do not
need to be a developer. Read [CONTRIBUTING.md](CONTRIBUTING.md) to get started, or
just [open an issue](https://github.com/ds-wizard/translations-hub/issues/new/choose)
and we will help you along.

Contributors are credited in the `README.md` of each language and on the hub page.
Come and say hello on [Discord](https://discord.gg/MW3H9tdMcT).

## Repository structure

```
<version>/              one directory per DSW minor version, e.g. 5.0/
  wizard.pot            message template for the application
  mail.pot              message template for emails
  <code>/               one directory per language, named by its code, e.g. cs, pt-BR
    wizard.po           application translation
    mail.po             email translation
    locale.json         language name and licence
    README.md           contributors
scripts/
  build_site.py         checks every translation and builds the site
  package.py            fills in PO headers for upload
```

## History

This repository replaces [wizard-locales](https://github.com/ds-wizard/wizard-locales)
and the Weblate service at localize.ds-wizard.org from DSW 5.0 on. Translations for
older versions and their history stay in that archived repository.

## Licence

All translations are licensed under the
[Creative Commons Attribution 4.0 (CC BY 4.0)](LICENSE).
