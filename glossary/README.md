# Glossary

Shared terminology, so a term such as *Knowledge Model* is translated the same way
everywhere in DSW, by people and by AI tools alike.

- [`terms.csv`](terms.csv) lists the English terms with a short definition
  (`term,definition`). It is the same for every language.
- `<code>.csv` (such as [`de.csv`](de.csv)) holds the agreed translations for one
  language (`term,translation,note`). Use `note` for gender, plural, what to avoid
  or why a translation was chosen.

The glossary covers all DSW versions. The first translations were taken from how
each language already translated these terms in 5.0; empty cells are still to be
agreed.

## Changing the glossary

- **Translating a term or improving one:** edit your language's file in a pull
  request. If you change an agreed term, say why, and ideally update the PO files
  to match in the same pull request.
- **Adding a term:** add it to `terms.csv` with a definition first; then it can
  appear in the language files. Add terms that are specific to DSW or that people
  tend to translate inconsistently, not everyday words.
- **Adding a language:** copy the `term` column of `terms.csv` into
  `<code>.csv` with the header `term,translation,note`.

The check on pull requests makes sure each language file has the right columns
and only uses terms from `terms.csv`. The files are also published at
`https://ds-wizard.org/translations-hub/glossary/<code>.csv`.

Any spreadsheet program can edit these files; save as CSV with UTF-8 encoding.
