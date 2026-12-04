---
name: translate
description: Translate or review DSW messages in this repository's PO files with the shared glossary, then check and prepare a pull request. Use when asked to translate missing messages, review fuzzy ones, or improve a language (e.g. "translate the German emails", "finish Czech", "review fuzzy entries in fr").
---

# Translate DSW messages

Follow the rules in AGENTS.md. This is the workflow.

## 1. Decide what to work on

- Language code: the directory name, e.g. `de`, `zh-Hant`. If it does not exist,
  stop and point to "Starting a new language" in CONTRIBUTING.md.
- Version: the highest version directory unless the user names one.
- File: `wizard.po` (application) or `mail.po` (emails); both if not specified.
  For a knowledge model or document template the file is
  `knowledge-models/<org>/<id>/<version>/<code>.po` or
  `templates/<org>/<id>/<version>/<code>.po` (newest version unless named), and
  its template is `messages.pot` next to it.
- Task: missing messages (default), fuzzy messages to review, or both.

Show progress first: `msgfmt --statistics -o /dev/null <version>/<code>/<file>.po`.

## 2. Extract a work file

Work in a scratch directory, never in the repository tree.

```bash
# missing messages
msgattrib --untranslated --no-obsolete --no-wrap <version>/<code>/<file>.po -o "$WORK/todo.po"
# or fuzzy messages to review
msgattrib --only-fuzzy --no-obsolete --no-wrap <version>/<code>/<file>.po -o "$WORK/todo.po"
```

For `wizard.po`, which can have hundreds of missing messages, translate in batches
of about 100 entries and agree the size with the user if it is large. Knowledge
model messages are long Markdown texts: use batches of about 30.

## 3. Prepare context

- Read `glossary/terms.csv` and `glossary/<code>.csv`. Use the agreed
  translation for every glossary term, inflected as the grammar requires.
- Read 30–50 translated entries from the same file for tone and form of address
  (formal or informal "you"), e.g.
  `msgattrib --translated --no-fuzzy --no-wrap <version>/<code>/<file>.po | head -200`.
- Check the `Plural-Forms` header for how many plural forms to fill.
- The `#:` reference comments say where a message appears (Elm module for the
  application, Jinja template for emails); use them to understand context.

## 4. Translate

Edit only `msgstr` values in `$WORK/todo.po`. Keep placeholders (`%s`), HTML,
Markdown and surrounding spaces. Leave `msgstr` empty when unsure, and list those
messages for the user. When reviewing fuzzy entries, fix the translation if
needed and remove the `fuzzy` flag only from entries you have checked.

## 5. Merge back without reordering

```bash
msgcat --use-first --no-wrap "$WORK/todo.po" <version>/<code>/<file>.po -o "$WORK/merged.po"
msgmerge --quiet --no-wrap --no-fuzzy-matching "$WORK/merged.po" <version>/<version-pot> -o <version>/<code>/<file>.po
```

where `<version-pot>` is `wizard.pot` or `mail.pot` in the same version directory
(for knowledge models and templates, use their paths and `messages.pot`).
`msgmerge` restores the POT order, so the diff shows only the changed entries.

## 6. Check

```bash
python scripts/build_site.py -o _site/
git diff --stat
```

The check must pass. The diff must touch only `msgstr` lines and fuzzy flags of
the intended file. Show the new statistics.

## 7. Pull request

Do not commit or push unless the user asks. When they do, the pull request must
say that AI was used and which tool (repository policy), list the version,
language and file, and list any messages left untranslated and any glossary
terms that seemed missing or wrong.
