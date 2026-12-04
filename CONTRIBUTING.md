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
   - Prefer the same terms throughout. Look at how existing messages translate
     *project*, *knowledge model* or *document template* before you choose a word.
   - If you are unsure, leave the message untranslated and say so in the pull
     request. English is shown in its place.
4. Save without line wrapping. In Poedit: Settings → Advanced → untick
   *Wrap at*. This keeps diffs small and readable.
5. Add yourself to the language's `README.md` under *Contributors* if you like,
   with your GitHub handle and ORCID if you have one.
6. Open a pull request. The automatic check tells you if a file is broken; the
   message explains how to fix it.

You do not need to fill in the PO header (`Project-Id-Version`, `Language`,
`X-Display-Name`). The hub sets it when it publishes the file.

### Trying your translation in DSW

Upload your `wizard.po` or `mail.po` in your DSW instance under Settings →
Translations, then enable the language. See the
[DSW guide](https://guide.ds-wizard.org/en/latest/application/administration/settings/translations/index.html).

## Starting a new language

After we have agreed on it in an issue, create the files with GNU gettext
(`msginit`), using the language code as the directory name (`cs`, `pt-BR`,
`zh-Hant`):

```bash
mkdir 5.0/xx
msginit --no-translator --no-wrap -l xx -i 5.0/wizard.pot -o 5.0/xx/wizard.po
msginit --no-translator --no-wrap -l xx -i 5.0/mail.pot -o 5.0/xx/mail.po
```

Then add `5.0/xx/locale.json`:

```json
{
  "name": "Language name in English",
  "description": "Language name in English locale for Wizard",
  "license": "CC-BY-4.0"
}
```

and a `5.0/xx/README.md` with a *Contributors* section (copy one from another
language). Poedit can create the PO files too: File → New from POT/PO file.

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
- Welcome first-time contributors and credit them in the language's `README.md`.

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
python scripts/build_site.py -o _site/
```

Commit and open a pull request. Once merged, `latest/` points to the new version
and translators should work in the new directory. Older versions stay published
as they are.
