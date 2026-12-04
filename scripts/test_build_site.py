"""Tests for build_site.py and package.py. Run: python -m unittest discover scripts"""
import json
import pathlib
import tempfile
import unittest

from build_site import build_site

POT = '''msgid ""
msgstr ""
"Project-Id-Version: dsw-client:{v}.0\\n"
"Language: \\n"
"Content-Type: text/plain; charset=UTF-8\\n"

msgid "Dashboard"
msgstr ""

msgid "Projects"
msgstr ""
'''

PO = '''msgid ""
msgstr ""
"Project-Id-Version: wizard-client:3.17.1\\n"
"Language: xx\\n"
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
        (vdir / f'{name}.pot').write_text(POT.format(v=version).replace('dsw-client', f'dsw-{kind}'))
        (vdir / 'cs' / f'{name}.po').write_text(po)
    (vdir / 'cs' / 'locale.json').write_text(json.dumps({'name': 'Czech'}))


class BuildSiteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / 'repo'
        self.site = pathlib.Path(self.tmp.name) / 'site'

    def tearDown(self):
        self.tmp.cleanup()

    def test_builds_packaged_files_stats_and_latest(self):
        make_version(self.root, '5.0')
        make_version(self.root, '5.1')
        self.assertEqual(build_site(self.root, self.site), [])
        index = json.loads((self.site / 'index.json').read_text())
        self.assertEqual(index['latest'], '5.1')
        self.assertEqual([v['version'] for v in index['versions']], ['5.1', '5.0'])
        cs = index['versions'][0]['locales'][0]
        self.assertEqual(cs['wizard'], {'path': '5.1/cs/wizard.po', 'translated': 1,
                                        'fuzzy': 0, 'untranslated': 1, 'percent': 50})
        packaged = (self.site / 'latest' / 'cs' / 'mail.po').read_text()
        self.assertIn('Project-Id-Version: dsw-mail-templates:5.1.0', packaged)
        self.assertIn('Language: cs', packaged)
        self.assertIn('X-Display-Name: Czech', packaged)
        self.assertTrue((self.site / '5.0' / 'wizard.pot').is_file())
        self.assertIn('Czech', (self.site / 'index.html').read_text())

    def test_reports_broken_and_outdated_po(self):
        make_version(self.root, '5.0', po=PO.replace('msgstr "Přehled"', 'msgstr "unterminated'))
        problems = build_site(self.root, self.site)
        self.assertTrue(problems)
        make_version(self.root, '5.1', po=PO.replace('msgid "Projects"', 'msgid "Gone"'))
        problems = build_site(self.root, self.site)
        self.assertTrue(any('not in sync' in p for p in problems))

    def test_rejects_bad_directory_name(self):
        make_version(self.root, '5.0')
        (self.root / '5.0' / 'cs').rename(self.root / '5.0' / 'pt_BR')
        self.assertTrue(any('language code' in p for p in build_site(self.root, self.site)))


if __name__ == '__main__':
    unittest.main()
