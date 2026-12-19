"""Tests for build_site.py. Run: python -m unittest discover scripts"""
import json
import pathlib
import re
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
        self.assertEqual(cs['contributors'], [{'name': 'Jana Nováková'}])
        self.assertEqual(cs['wizard'], {'path': '5.1/cs/wizard.po', 'translated': 1,
                                        'fuzzy': 0, 'untranslated': 1, 'percent': 50})
        self.assertEqual((self.site / 'latest' / 'cs' / 'mail.po').read_bytes(),
                         (self.root / '5.1' / 'cs' / 'mail.po').read_bytes())
        self.assertTrue((self.site / '5.0' / 'wizard.pot').is_file())
        html = (self.site / '5.1' / 'index.html').read_text()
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

    def test_links_contributors(self):
        make_version(self.root, '5.0')
        people = self.root / 'contributors.csv'
        people.write_text('name,orcid,github,homepage\nJana Nováková,0000-0001-2345-678X,jana,\n')
        self.assertEqual(build_site(self.root, self.site), [])
        page = (self.site / '5.0' / 'index.html').read_text()
        self.assertIn('href="https://orcid.org/0000-0001-2345-678X"', page)
        self.assertIn('href="https://github.com/jana"', page)
        self.assertNotIn('Homepage', page)
        people.write_text('name,orcid,github,homepage\nJana Nováková,123,@jana,javascript:x\n')
        problems = '\n'.join(build_site(self.root, self.site))
        for column in ('orcid', 'github', 'homepage'):
            self.assertIn(f'is not a valid {column}', problems)

    def test_checks_and_publishes_glossary(self):
        make_version(self.root, '5.0')
        glossary = self.root / 'glossary'
        glossary.mkdir()
        (glossary / 'terms.csv').write_text('term,definition\nProject,Work on a questionnaire.\n')
        (glossary / 'cs.csv').write_text('term,translation,note\nProject,Projekt,\n')
        self.assertEqual(build_site(self.root, self.site), [])
        self.assertTrue((self.site / 'glossary' / 'cs.csv').is_file())
        page = (self.site / 'glossary' / 'index.html').read_text()
        for text in ('Work on a questionnaire.', 'Projekt', 'Čeština'):
            self.assertIn(text, page)
        (glossary / 'de.csv').write_text('term,translation,note\nProjekt,Projekt,\n')
        (glossary / 'fr.csv').write_text('term,translation\nProject,Projet\n')
        problems = '\n'.join(build_site(self.root, self.site))
        self.assertIn('not in terms.csv', problems)
        self.assertIn('columns must be', problems)


ABOUT = '''[about]
name = Common <Model>
description = For planning.

[links]
GitHub = https://github.com/ds-wizard/example
'''


def make_content(root: pathlib.Path, kind: str, version: str, files: dict[str, str] | None = None,
                 item: str = 'dsw.root'):
    vdir = root / kind / item / version
    vdir.mkdir(parents=True)
    (vdir.parent / 'about.ini').write_text(ABOUT)
    coordinate = f'{item}:{version}'
    (vdir / 'messages.pot').write_text(POT.replace('dsw-{kind}:{v}.0', coordinate))
    for name, content in (files or {'cs.po': PO}).items():
        (vdir / name).write_text(content.replace('dsw-{kind}:{v}.0', coordinate))


class ContentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / 'repo'
        self.site = pathlib.Path(self.tmp.name) / 'site'
        make_version(self.root, '5.0')

    def tearDown(self):
        self.tmp.cleanup()

    def test_publishes_knowledge_models_and_templates_with_latest(self):
        make_content(self.root, 'knowledge-models', '2.8.1')
        make_content(self.root, 'knowledge-models', '2.10.0')
        make_content(self.root, 'templates', '3.0.0')
        self.assertEqual(build_site(self.root, self.site), [])
        index = json.loads((self.site / 'index.json').read_text())
        km = index['knowledgeModels'][0]
        self.assertEqual((km['id'], km['latest']), ('dsw.root', '2.10.0'))
        self.assertEqual([v['version'] for v in km['versions']], ['2.10.0', '2.8.1'])
        cs = km['versions'][0]['locales'][0]
        self.assertEqual((cs['code'], cs['name'], cs['percent']), ('cs', 'Čeština', 50))
        self.assertEqual(cs['path'], 'knowledge-models/dsw.root/2.10.0/cs.po')
        self.assertTrue((self.site / 'knowledge-models/dsw.root/latest/cs.po').is_file())
        self.assertEqual(index['documentTemplates'][0]['latest'], '3.0.0')
        page = (self.site / 'templates/dsw.root/index.html').read_text()
        self.assertIn('<h1>Common &lt;Model&gt;</h1>', page)
        self.assertIn('href="https://github.com/ds-wizard/example"', page)
        self.assertIn('href="https://registry.ds-wizard.org/document-templates/dsw.root:3.0.0"', page)

    def test_lists_a_template_that_has_no_versions_yet(self):
        item = self.root / 'templates' / 'dsw.report'
        item.mkdir(parents=True)
        (item / 'about.ini').write_text(ABOUT)
        self.assertEqual(build_site(self.root, self.site), [])
        self.assertIsNone(json.loads((self.site / 'index.json').read_text())['documentTemplates'][0]['latest'])
        self.assertIn('href="../templates/dsw.report/"', (self.site / 'templates/index.html').read_text())
        self.assertIn('Waiting for its first translation', (self.site / 'templates/dsw.report/index.html').read_text())

    def test_reports_missing_or_broken_about(self):
        make_content(self.root, 'templates', '3.0.0')
        about = self.root / 'templates/dsw.root/about.ini'
        about.write_text('[about]\nname = Report\n[links]\nGitHub = javascript:alert(1)\n')
        problems = '\n'.join(build_site(self.root, self.site))
        self.assertIn('"description" is missing', problems)
        self.assertIn('link "GitHub" must start with https://', problems)
        about.write_text('name = no section\n')
        self.assertTrue(any('about.ini' in p for p in build_site(self.root, self.site)))

    def test_writes_a_page_per_version_with_working_links(self):
        make_version(self.root, '5.1')
        make_content(self.root, 'knowledge-models', '2.8.1')
        make_content(self.root, 'knowledge-models', '2.10.0')
        self.assertEqual(build_site(self.root, self.site), [])
        app = (self.site / 'application' / 'index.html').read_text()
        self.assertIn('href="../5.0/"', app)
        self.assertIn('href="../5.1/cs/wizard.po"', app)
        item = (self.site / 'knowledge-models/dsw.root/index.html').read_text()
        self.assertIn('2.8.1/cs.po"', item)
        self.assertIn('2.10.0/cs.po"', item)
        old = (self.site / '5.0' / 'index.html').read_text()
        self.assertIn('<title>DSW 5.0 · DSW Translations</title>', old)
        self.assertIn('href="../5.0/cs/wizard.po"', old)
        self.assertIn('href="../5.1/"', old)
        km = (self.site / 'knowledge-models/dsw.root/2.8.1/index.html').read_text()
        self.assertIn('href="../2.10.0/"', km)
        self.assertIn('href="../../../"', km)
        self.assertTrue((self.site / 'latest' / 'index.html').is_file())
        self.assertTrue((self.site / 'knowledge-models/dsw.root/latest/index.html').is_file())
        # every relative link on every page points to a file or directory of the site
        for page in self.site.rglob('index.html'):
            for href in re.findall(r'(?:href|src)="(?!https:)([^"#]+)', page.read_text()):
                target = page.parent / href
                self.assertTrue((target / 'index.html' if target.is_dir() else target).is_file(), f'{page}: {href}')

    def test_checks_language_from_file_name_and_version_header(self):
        make_content(self.root, 'templates', '3.0.0', {
            'de.po': PO,
            'pt_BR.po': PO,
            'cs.po': PO.replace('dsw-{kind}:{v}.0', 'dsw.root:2.0.0'),
        })
        problems = '\n'.join(build_site(self.root, self.site))
        self.assertIn('"Language" must be "de"', problems)
        self.assertIn('pt_BR.po: file name must be a language code', problems)
        self.assertIn('"Project-Id-Version" must be "dsw.root:3.0.0"', problems)

    def test_takes_the_whole_id_from_the_directory(self):
        make_content(self.root, 'templates', '2.0.1', item='dmp.eosc.cz.rda-madmp')
        self.assertEqual(build_site(self.root, self.site), [])
        item = json.loads((self.site / 'index.json').read_text())['documentTemplates'][0]
        self.assertEqual((item['id'], item['path']), ('dmp.eosc.cz.rda-madmp', 'templates/dmp.eosc.cz.rda-madmp'))
        self.assertTrue((self.site / 'templates/dmp.eosc.cz.rda-madmp/latest/cs.po').is_file())
        for path in (self.root / 'templates/dmp.eosc.cz.rda-madmp/2.0.1').iterdir():  # as dsw-tdk writes it
            path.write_text(path.read_text().replace('madmp:2.0.1', 'madmp:2.0.1 2.0.1'))
        self.assertEqual(build_site(self.root, self.site), [])
        (self.root / 'templates/dmp.eosc.cz.rda-madmp').rename(self.root / 'templates/dmp.rda-madmp')
        self.assertTrue(any('must be "dmp.rda-madmp:2.0.1"' in p for p in build_site(self.root, self.site)))

    def test_rejects_non_semver_version_dir(self):
        make_content(self.root, 'templates', '3.0')
        self.assertTrue(any('must be a version like' in p for p in build_site(self.root, self.site)))


if __name__ == '__main__':
    unittest.main()
