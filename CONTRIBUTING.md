# Contributing to DSW Translations

Thank you for helping to bring DSW to more people in their own language. This guide
covers everything from fixing one word to maintaining a whole language.

If anything here is unclear, ask in an [issue](https://github.com/ds-wizard/translations-hub/issues/new/choose)
or on [Discord](https://discord.gg/MW3H9tdMcT). No question is too small.

## Ways to help

- **Report a wrong or awkward translation.** Open a
  [translation feedback issue](https://github.com/ds-wizard/translations-hub/issues/new?template=translation-feedback.yml).
  No tools needed.
- **Translate missing messages or fix existing ones** in a language that is already
  here, with a pull request (see below).
- **Review a pull request** for your language. A second pair of native eyes is the
  best quality check we have.
- **Start a new language.** Open a
  [new language issue](https://github.com/ds-wizard/translations-hub/issues/new?template=new-language.yml)
  first, so we can set it up with you and nobody duplicates the work.

## Translating with a pull request

Translations are gettext PO files. Any PO editor works; we recommend
[Poedit](https://poedit.net/), which is free and shows what is left to translate.

1. Fork this repository and clone your fork, or use GitHub's web editor for small
   changes.
2. Open the file for the newest version, for example `5.0/de/wizard.po` for the
   German interface or `5.0/de/mail.po` for German emails.
3. Translate. Things to keep in mind:
   - Keep placeholders such as `%s`, HTML tags and Markdown exactly as they are.
     You may move them within the sentence.
   - Entries marked *fuzzy* (Poedit: *Needs work*) are unconfirmed guesses, for
     example from machine translation or an older version. Check them and clear
     the mark when they are right.
   - Use the agreed terms from the [glossary](glossary/) for your language, such
     as how to translate *project*, *knowledge model* or *document template*.
   - If you are unsure, leave the message untranslated and say so in the pull
     request. English is shown in its place.
4. Save without line wrapping. In Poedit: Settings → Advanced → untick
   *Wrap at*. This keeps diffs small and readable.
5. Credit yourself: add a line like `# Jana Nováková <jana@example.org>, 2026.`
   to the comments at the top of the file, or add the year to your existing line.
   These names are shown on the site, in the details of the language (email
   addresses are not). To link your name, add a row to
   [`contributors.csv`](contributors.csv) with exactly the same name and your ORCID
   iD, GitHub username or homepage; leave empty what you do not want to share.
6. Open a pull request. The automatic check tells you if a file is broken; the
   message explains how to fix it.

Leave the rest of the header alone. DSW reads `Language`, `X-Display-Name` (the
language's name in that language) and `Project-Id-Version` from it on upload, and
the check makes sure they are right.

### Using AI

AI tools are welcome to help. Say in the pull request that you used AI and which
tool; a maintainer then reviews it like any other contribution. You are
responsible for what you submit, so read the result, especially messages people
see often. [AGENTS.md](AGENTS.md) has the rules and workflow for AI agents.

### Knowledge models and document templates

They work the same way, with one PO file per language:
`knowledge-models/<id>/<version>/<code>.po` or
`templates/<id>/<version>/<code>.po`. Work in the newest version directory.

Knowledge model messages are long: question texts, advice and resource pages in
Markdown. Keep the Markdown (links, lists, emphasis) intact and translate the link
text, not the URL. Use the knowledge model preview in DSW to see the context of a
message; the `#:` comment above each message says which entity it belongs to,
such as `question/<uuid>/text`.

To add a language, create its file from the template:

```bash
msginit --no-translator --no-wrap -l pl -i knowledge-models/dsw.root/2.8.1/messages.pot \
  -o knowledge-models/dsw.root/2.8.1/pl.po
```

then set `X-Display-Name` (and `Language` for codes like `pt-BR`) as described in
[Starting a new language](#starting-a-new-language).

To try a translation, import it on the *Locales* tab of the knowledge model or
document template detail in DSW. For templates, `dsw-tdk` can also render a test
document with a PO file.

### Trying your translation in DSW

Upload your `wizard.po` or `mail.po` in your DSW instance under Settings →
Translations, then enable the language. See the
[DSW guide](https://guide.ds-wizard.org/en/latest/application/administration/settings/translations/index.html).

## Starting a new language

After we have agreed on it in an issue, create the two PO files from the
templates with GNU gettext. The directory is the language code, as DSW uses it
(`pl`, `pt-BR`, `zh-Hant`):

```bash
mkdir 5.0/pl
msginit --no-translator --no-wrap -l pl -i 5.0/wizard.pot -o 5.0/pl/wizard.po
msginit --no-translator --no-wrap -l pl -i 5.0/mail.pot -o 5.0/pl/mail.po
```

`msginit` fills in `Language` and the plural rules. In both files, then:

- set `X-Display-Name` to the language's own name, such as `Polski`;
- for a code with a region or script, change `Language` to the directory name
  (`msginit -l pt_BR` writes `pt_BR`, but it must be `pt-BR`);
- replace the instruction comments at the top with your credit line.

Poedit can create the files too (File → New from POT/PO file); check the same
header fields afterwards. Finally, start the language's glossary: copy the `term`
column of [`glossary/terms.csv`](glossary/terms.csv) into `glossary/pl.csv` with the
header `term,translation,note`.

## Checking locally

The same check that runs on pull requests needs Python 3.10+ and GNU gettext:

```bash
python scripts/build_site.py -o _site/
```

It lists every problem it finds. Open `_site/index.html` to see the result.

## For maintainers

### Reviewing

- Merge only when the check is green.
- For larger changes, ask another speaker of the language to review if one is
  around; if not, a check that nothing is obviously broken is enough. Translations
  can always be improved later.
- Check that AI use is disclosed where it was used.
- Welcome first-time contributors and make sure they have a credit line.

### Preparing a new DSW version

When a new minor version is released (for example 5.1), copy the previous version
and merge in the new message templates from
[engine-frontend](https://github.com/ds-wizard/engine-frontend/tags) (`wizard.pot`)
and [engine-tools](https://github.com/ds-wizard/engine-tools/tags) (`mail.pot`):

```bash
cp -R 5.0 5.1
cp /path/to/new/wizard.pot /path/to/new/mail.pot 5.1/
for po in 5.1/*/wizard.po 5.1/*/mail.po; do
  msgmerge --update --no-wrap --backup=none "$po" "5.1/$(basename "$po" .po).pot"
done
# msgmerge keeps the old Project-Id-Version; take it from the new templates
sed -i.bak 's/^"Project-Id-Version: dsw-client:.*\\n"$/"Project-Id-Version: dsw-client:5.1.0\\n"/' 5.1/*/wizard.po
sed -i.bak 's/^"Project-Id-Version: dsw-mail-templates:.*\\n"$/"Project-Id-Version: dsw-mail-templates:5.1.0\\n"/' 5.1/*/mail.po
rm 5.1/*/*.bak
python scripts/build_site.py -o _site/
```

Use the exact `Project-Id-Version` values from the new POT files; the check
tells you if they differ.

Commit and open a pull request. Once merged, `latest/` points to the new version
and translators should work in the new directory. Older versions stay published
as they are.

### Adding a knowledge model or template version

Only official `dsw:*` knowledge models and document templates are hosted here for
now. For a new version (or a new package), get its message template:

- knowledge model: in DSW, open the knowledge model version and use
  *Export .pot file*;
- document template: in a checkout of the template at its release tag, run
  `dsw-tdk pot -o messages.pot` with the `dsw-tdk` version matching DSW.

A new package also needs `<id>/about.ini`, which the site shows on its page.
Links are optional and can have any label:

```ini
[about]
name = Questionnaire Report
description = Exported questions and answers from a questionnaire

[links]
DSW Registry = https://registry.ds-wizard.org/document-templates/dsw.questionnaire-report:3.0.0
GitHub = https://github.com/ds-wizard/questionnaire-report-template
```

With only this file, the package is listed as waiting for its first translation.

Then create the version directory and carry the translations over:

```bash
NEW=knowledge-models/dsw.root/2.9.0 OLD=knowledge-models/dsw.root/2.8.1
mkdir -p $NEW && cp /path/to/exported.pot $NEW/messages.pot
for po in $OLD/*.po; do
  msgmerge --no-wrap "$po" $NEW/messages.pot -o "$NEW/$(basename "$po")"
done
# set Project-Id-Version in each new PO file to the one in messages.pot
sed -i.bak 's/^"Project-Id-Version: dsw.root:.*\\n"$/"Project-Id-Version: dsw.root:2.9.0\\n"/' $NEW/*.po
rm $NEW/*.bak
python scripts/build_site.py -o _site/
```

`msgmerge` marks messages whose source text changed as fuzzy, so translators can
review them. DSW can also copy locales to a new knowledge model version when
publishing, but this repository stays the source the hub publishes.
