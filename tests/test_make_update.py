# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test di tools/make_update.py.
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import make_update as mu  # noqa: E402

RSS = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>py-portapack</title>
<item><title>/py-Software/py-Zen/py-Zen_1.25.1b_win64_rev15.zip</title><pubDate>Thu, 10 Dec 2026 15:08:18 UT</pubDate></item>
<item><title>/py-Software/py-Zen/py-Zen_1.26b_win64_rev17.zip</title><pubDate>Fri, 11 Dec 2026 16:24:03 UT</pubDate></item>
<item><title>/py-Software/py-Zen/py-Zen_launcher_1.3.1_rev17.source.zip</title><pubDate>Fri, 11 Dec 2026 16:24:03 UT</pubDate></item>
<item><title>/py-Software/py-Firefox/py-Firefox_162.0_win64_rev18_launcher.zip</title><pubDate>Fri, 11 Dec 2026 16:08:30 UT</pubDate></item>
<item><title>/py-Software/py-KeePass-1/py-KeePass-1_1.44_win64_rev9.zip</title><pubDate>Wed, 09 Dec 2026 12:08:47 UT</pubDate></item>
<item><title>/py-Software/py-KeePass-1/py-KeePass-1_1.44_win64_rev17.zip</title><pubDate>Fri, 11 Dec 2026 16:09:21 UT</pubDate></item>
<item><title>/py-Launch/py-Launch_1.3.1.zip</title><pubDate>Fri, 11 Dec 2026 16:09:21 UT</pubDate></item>
<item><title>/py-Software/README.md</title><pubDate>Fri, 11 Dec 2026 16:09:21 UT</pubDate></item>
</channel></rss>"""


class TestMakeUpdate(unittest.TestCase):
    def test_latest_revision_per_package(self):
        pkgs = mu.latest(mu.parse_rss(RSS))
        self.assertEqual([(p.name, p.version, p.revision) for p in pkgs],
                         [('py-Firefox', '162.0', 18), ('py-KeePass-1', '1.44', 17),
                          ('py-Zen', '1.26b', 17)])
        self.assertEqual(pkgs[0].link, 'https://sourceforge.net/projects/py-portapack/files/'
                         'py-Software/py-Firefox/py-Firefox_162.0_win64_rev18_launcher.zip/download')

    def test_xml_format_like_original(self):
        xml_text = mu.make_xml(mu.latest(mu.parse_rss(RSS)), 'it',
                               now='Sat, 12 Dec 2026 10:00:00 GMT')
        self.assertTrue(xml_text.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<rss'))
        root = ET.fromstring(xml_text.encode('utf-8'))
        items = root.findall('./channel/item')
        # Dal piu' recente, come la lista originale.
        self.assertEqual([i.findtext('name') for i in items],
                         ['py-Zen', 'py-KeePass-1', 'py-Firefox'])
        zen = items[0]
        self.assertEqual(zen.findtext('title'), 'py-Zen 1.26b [rev17]')
        self.assertEqual(zen.findtext('version'), '1.26b')
        self.assertEqual(zen.findtext('revision'), '17')
        self.assertEqual(zen.findtext('pubDate'), 'Fri, 11 Dec 2026 16:24:03 GMT')
        self.assertEqual(zen.findtext('category'), 'Internet')
        self.assertEqual(zen.findtext('description'), 'Name: py-Zen<br>Version: 1.26b<br>Revision: 17')

    def test_zip_holds_only_update_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml_path, zip_path = mu.write(mu.make_xml(mu.latest(mu.parse_rss(RSS))), tmp)
            with zipfile.ZipFile(zip_path) as zf:
                self.assertEqual(zf.namelist(), ['update.xml'])
                with open(xml_path, 'rb') as f:
                    self.assertEqual(zf.read('update.xml'), f.read())

    def test_main_with_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            rss = os.path.join(tmp, 'feed.xml')
            with open(rss, 'wb') as f:
                f.write(RSS)
            out = os.path.join(tmp, 'out')
            with open(os.devnull, 'w') as null:
                old, sys.stdout = sys.stdout, null
                try:
                    rc = mu.main(['--rss', rss, '--out', out])
                finally:
                    sys.stdout = old
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.isfile(os.path.join(out, 'update.xml.zip')))


if __name__ == '__main__':
    unittest.main()
