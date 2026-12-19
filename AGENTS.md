# Agent Instructions

Guidance for AI coding agents and AI-assisted translation in this repository.
People should read [CONTRIBUTING.md](CONTRIBUTING.md); everything there applies
to agents too.

## What this repository is

Community translations of the Data Stewardship Wizard (DSW) from 5.0 on: the
interface and emails, and the content of official knowledge models and document
templates. A translation is a gettext PO file that DSW administrators upload as
it is. GitHub Pages publishes every file unchanged at the same path under
`https://ds-wizard.org/translations-hub/`.

```
<version>/            DSW minor version, e.g. 5.0/ (the highest is the latest)
  wizard.pot          application messages (source, do not edit)
  mail.pot            email messages (source, do not edit)
  <code>/             language code, e.g. de, pt-BR, zh-Hant
    wizard.po         application translation
    mail.po           email translation
knowledge-models/<id>/about.ini          name, description and links for the site
knowledge-models/<id>/<version>/         e.g. knowledge-models/dsw.root/2.8.1/
  messages.pot        exported from DSW (source, do not edit)
  <code>.po           translation, e.g. cs.po
templates/<id>/<version>/                same, POT made with dsw-tdk
contributors.csv      links of the people credited in PO files, by name
glossary/
  terms.csv           English terms and definitions
  <code>.csv          agreed translations of those terms
scripts/build_site.py checks everything and builds the site
scripts/pages.py      the HTML pages; their styles and script are in assets/
```

There is no other metadata about translations: the PO header carries it. Never
guess a link in `contributors.csv`; add only what the person or a project page gives.

## Commands

```bash
python scripts/build_site.py -o _site/       # the check CI runs; must pass
python -m unittest discover scripts          # tests for the build script
msgfmt --statistics -o /dev/null 5.0/de/wizard.po   # progress of one file
```

They need Python 3.10+ and GNU gettext (`brew install gettext`, `apt install gettext`).

## Rules for PO files

- Never change a `msgid`, `msgid_plural`, `msgctxt` or the order of entries. Only
  `msgstr` values, fuzzy flags and translator comments are yours to edit.
- Keep the header as it is, apart from credit comments. CI requires
  `Language` to equal the directory name (or the file name for knowledge models
  and templates), `X-Display-Name` to be the language's
  own name for itself, and `Project-Id-Version` to equal the one in the POT.
- Keep placeholders (`%s`), HTML tags, Markdown, leading and trailing spaces and
  punctuation that is part of the UI. Placeholders may move within the sentence.
- Fill every plural form the header's `Plural-Forms` asks for (`msgstr[0]`,
  `msgstr[1]`, ...).
- Write without line wrapping (`--no-wrap` on every gettext tool).
- Knowledge model messages are long Markdown texts: keep the Markdown structure,
  translate link text but never URLs, and keep line breaks (`\n`) where the
  source has them.
- Work in the latest version directory unless asked otherwise. Leave older
  versions alone.
- Follow the glossary. If a needed term is missing or seems wrong, say so in the
  pull request rather than changing the glossary silently.
- Match the tone of existing translations in the same file: read some of them
  before you start.
- If you are not confident about a message, leave `msgstr` empty. DSW falls back
  to English, which is better than a wrong translation.

## Translating with AI

Use the [translate skill](.claude/skills/translate/SKILL.md) for the step-by-step
workflow. In short: extract the messages to work on with `msgattrib`, translate
that small file, merge it back with `msgcat` and `msgmerge`, then run the check.
Never rewrite a whole PO file by hand; files have about 2,000 entries.

### Policy

AI-assisted translations are welcome and can be merged as final when:

1. the pull request says that AI was used and which tool, and
2. a maintainer approves it.

The person who opens the pull request is responsible for it. A review by a speaker
of the language is always appreciated. AI tools are not credited as translators:
add credit comments only for people.

## Changing the scripts or workflows

Keep `scripts/` to the Python standard library plus GNU gettext. Add or update a
test in `scripts/test_build_site.py` for behaviour you change. Keep the published
file layout stable: people and tools rely on those URLs.
