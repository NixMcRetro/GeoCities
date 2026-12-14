"""One end-to-end smoke test for the generated-only Geo21 demo."""
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest
from urllib.parse import urlsplit

from geocities_rebuild.demo import build


class DemoTest(unittest.TestCase):
    def test_generated_archive_to_static_website(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'demo'
            result = build(root)
            self.assertEqual(len(result['records']), 16)
            self.assertEqual(result['distinct_payloads'], 9)
            self.assertEqual(len(result['missing']), 4)
            self.assertEqual(len({m['member'] for m in result['records']}), 16)
            site = root / 'site'
            pages = list(site.rglob('*.html'))
            self.assertEqual(len(pages), 8)
            count = 0
            test = self

            class Links(HTMLParser):
                def handle_starttag(self, tag, attrs):
                    nonlocal count
                    for key, value in attrs:
                        if key not in ('href', 'src'):
                            continue
                        parsed = urlsplit(value)
                        test.assertFalse(parsed.scheme or parsed.netloc)
                        target = (self.file.parent / parsed.path).resolve()
                        test.assertTrue(target.is_relative_to(site))
                        test.assertTrue(target.is_file(), value)
                        if parsed.fragment:
                            test.assertIn(f'id="{parsed.fragment}"', target.read_text())
                        count += 1

            for path in pages:
                parser = Links()
                parser.file = path
                parser.feed(path.read_text())
            self.assertEqual(count, 52)
            self.assertIn('My first web page.', next(site.glob('replay/1999-06-15/00/**/index.html')).read_text())
            self.assertIn('Updated: new computer collection!', next(site.glob('replay/2001-09-02/08/**/index.html')).read_text())


if __name__ == '__main__':
    unittest.main()
