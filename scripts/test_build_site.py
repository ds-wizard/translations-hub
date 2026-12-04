"""Tests for build_site.py. Run: python -m unittest discover scripts"""
import json
import pathlib
import tempfile
import unittest

from build_site import build_site

POT = '''msgid ""
msgstr ""
"Project-Id-Version: dsw-{kind}:{v}.0\\n"
"Language: \\n"
"X-Display-Name: \\n"
"Content-Type: text/plain; charset=UTF-8\\n"

msgid "Dashboard"
msgstr ""

msgid "Projects"
msgstr ""
'''

PO = '''# Jana Nováková <jana@example.org>, 2025, 2026.
# Weblate <noreply-mt-weblate@weblate.org>, 2025.
msgid ""
msgstr ""
"Project-Id-Version: dsw-{kind}:{v}.0\\n"
"Language: cs\\n"
"X-Display-Name: Čeština\\n"
"Content-Type: text/plain; charset=UTF-8\\n"

msgid "Dashboard"
msgstr "Přehled"

msgid "Projects"
msgstr ""
'''


def make_version(root: pathlib.Path, version: str, po: str = PO):
    vdir = root / version
    (vdir / 'cs').mkdir(parents=True)
    for name, kind in (('wizard', 'client'), ('mail', 'mail-templates')):
        (vdir / f'{name}.pot').write_text(POT.format(kind=kind, v=version))
        (vdir / 'cs' / f'{name}.po').write_text(po.format(kind=kind, v=version))


class BuildSiteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / 'repo'
        self.site = pathlib.Path(self.tmp.name) / 'site'

    def tearDown(self):
        self.tmp.cleanup()

    def test_publishes_files_unchanged_with_stats_and_latest(self):
        make_version(self.root, '5.0')
        make_version(self.root, '5.1')
        self.assertEqual(build_site(self.root, self.site), [])
        index = json.loads((self.site / 'index.json').read_text())
        self.assertEqual(index['latest'], '5.1')
        self.assertEqual([v['version'] for v in index['versions']], ['5.1', '5.0'])
        cs = index['versions'][0]['locales'][0]
        self.assertEqual(cs['name'], 'Čeština')
        self.assertEqual(cs['contributors'], ['Jana Nováková'])
        self.assertEqual(cs['wizard'], {'path': '5.1/cs/wizard.po', 'translated': 1,
                                        'fuzzy': 0, 'untranslated': 1, 'percent': 50})
        self.assertEqual((self.site / 'latest' / 'cs' / 'mail.po').read_bytes(),
                         (self.root / '5.1' / 'cs' / 'mail.po').read_bytes())
        self.assertTrue((self.site / '5.0' / 'wizard.pot').is_file())
        html = (self.site / 'index.html').read_text()
        self.assertIn('Jana Nováková', html)
        self.assertNotIn('jana@example.org', html)

    def test_reports_broken_and_outdated_po(self):
        make_version(self.root, '5.0', po=PO.replace('msgstr "Přehled"', 'msgstr "unterminated'))
        self.assertTrue(build_site(self.root, self.site))
        make_version(self.root, '5.1', po=PO.replace('msgid "Projects"', 'msgid "Gone"'))
        self.assertTrue(any('not in sync' in p for p in build_site(self.root, self.site)))

    def test_reports_wrong_headers(self):
        make_version(self.root, '5.0', po=PO.replace('Language: cs', 'Language: cs_CZ')
                     .replace('Čeština', '').replace('{v}.0', '4.35.0'))
        problems = '\n'.join(build_site(self.root, self.site))
        for field in ('"Language" must be "cs"', 'X-Display-Name', 'Project-Id-Version'):
            self.assertIn(field, problems)

    def test_rejects_bad_directory_name(self):
        make_version(self.root, '5.0')
        (self.root / '5.0' / 'cs').rename(self.root / '5.0' / 'pt_BR')
        self.assertTrue(any('language code' in p for p in build_site(self.root, self.site)))

    def test_checks_and_publishes_glossary(self):
        make_version(self.root, '5.0')
        glossary = self.root / 'glossary'
        glossary.mkdir()
        (glossary / 'terms.csv').write_text('term,definition\nProject,Work on a questionnaire.\n')
        (glossary / 'cs.csv').write_text('term,translation,note\nProject,Projekt,\n')
        self.assertEqual(build_site(self.root, self.site), [])
        self.assertTrue((self.site / 'glossary' / 'cs.csv').is_file())
        (glossary / 'de.csv').write_text('term,translation,note\nProjekt,Projekt,\n')
        (glossary / 'fr.csv').write_text('term,translation\nProject,Projet\n')
        problems = '\n'.join(build_site(self.root, self.site))
        self.assertIn('not in terms.csv', problems)
        self.assertIn('columns must be', problems)


if __name__ == '__main__':
    unittest.main()
