"""Tests for check_site.py: it passes on the site and fails on each kind of drift.

Run from the repo root: python3 -I scripts/test_check_site.py
Each test copies the checked files to a temporary directory, changes one fact and runs the check.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name('check_site.py')
SITE = SCRIPT.parent.parent


def run(root):
    p = subprocess.run([sys.executable, '-I', str(SCRIPT), str(root)], capture_output=True, text=True, encoding='utf-8')
    return p.returncode, p.stdout + p.stderr


class CheckSite(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for name in ('index.html', '404.html', 'sitemap.xml'):
            shutil.copy(SITE / name, self.tmp / name)
        shutil.copytree(SITE / 'images', self.tmp / 'images')

    def edit(self, name, old, new):
        path = self.tmp / name
        text = path.read_text(encoding='utf-8')
        self.assertIn(old, text, f'{name} no longer contains the text this test changes')
        path.write_text(text.replace(old, new), encoding='utf-8')

    def assertFails(self, *expected):
        code, out = run(self.tmp)
        self.assertEqual(code, 1, out)
        for text in expected:
            self.assertIn(text, out)

    def test_site_passes(self):
        code, out = run(SITE)
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith('OK'), out)

    def test_unchanged_copy_passes(self):
        code, out = run(self.tmp)
        self.assertEqual(code, 0, out)

    def test_shown_phone(self):
        self.edit('index.html', '</svg>(828) 338-8956</a>', '</svg>(828) 338-8957</a>')
        self.assertFails('phone (828) 338-8957 is shown')

    def test_tel_link_on_404_page(self):
        self.edit('404.html', 'tel:+18283388956', 'tel:+18283388965')
        self.assertFails('404.html: link tel:+18283388965')

    def test_json_ld_telephone(self):
        self.edit('index.html', '"telephone": "+1-828-338-8956"', '"telephone": "+1-828-338-8955"')
        self.assertFails('the JSON-LD telephone is +1-828-338-8955')

    def test_json_ld_closing_time(self):
        self.edit('index.html', '"closes": "20:00"', '"closes": "21:00"')
        self.assertFails('"7:00 AM – 9:00 PM" are not in the visible text', '"8:00 PM" is not a JSON-LD')

    def test_one_shown_time(self):
        self.edit('index.html', 'Gate access 7 AM – 8 PM daily', 'Gate access 7 AM – 9 PM daily')
        self.assertFails('visible text: "9 PM" is not a JSON-LD opening or closing time')

    def test_meta_description_time(self):
        self.edit('index.html', 'Gate access 7 AM–8 PM.', 'Gate access 6 AM–8 PM.')
        self.assertFails('meta description: "6 AM"')

    def test_seven_days_not_stated(self):
        for old, new in (('Every day', 'Weekdays'), ('every day', 'weekdays'), ('daily', 'weekdays')):
            self.edit('index.html', old, new)
        self.assertFails('never says "every day" or "daily"')

    def test_json_ld_postal_code(self):
        self.edit('index.html', '"postalCode": "28804"', '"postalCode": "28803"')
        self.assertFails('"Asheville, NC 28803" is not in the visible text', 'does not point at 11 Gorman Bridge Rd, 28803')

    def test_directions_link(self):
        self.edit('index.html', 'destination=11+Gorman', 'destination=12+Gorman')
        self.assertFails('map link https://www.google.com/maps/dir/')

    def test_footer_address(self):
        self.edit('index.html', '<div>11 Gorman Bridge Rd, Asheville, NC 28804', '<div>12 Gorman Bridge Rd, Asheville, NC 28803')
        self.assertFails('address "12 Gorman Bridge Rd" is shown', 'address "Asheville, NC 28803" is shown')

    def test_map_link_house_number_prefix(self):
        self.edit('index.html', 'maps?q=11+Gorman', 'maps?q=211+Gorman')
        self.assertFails('map link https://www.google.com/maps?q=211+Gorman')

    def test_area_served_not_shown(self):
        self.edit('index.html', 'Serving Woodfin and Asheville.', 'Serving Asheville.')
        self.assertFails('the JSON-LD areaServed "Woodfin, NC" is not named in the visible text')

    def test_shown_email(self):
        self.edit('index.html', '<span>info@gormanministorage.com</span>', '<span>rent@gormanministorage.com</span>')
        self.assertFails('email rent@gormanministorage.com is shown or linked')

    def test_email_on_404_page(self):
        self.edit('404.html', '</p></main>', ' Email <a href="mailto:rent@gormanministorage.com">rent@gormanministorage.com</a>.</p></main>')
        self.assertFails('404.html: email rent@gormanministorage.com')

    def test_no_phone_shown(self):
        self.edit('index.html', '(828) 338-8956', 'Call us')
        self.assertFails('no phone number is shown')

    def test_sitemap_wrong_root(self):
        self.edit('sitemap.xml', 'urlset', 'sitemapindex')
        self.assertFails('not a sitemap urlset')

    def test_no_selfstorage_block(self):
        self.edit('index.html', '"@type": "SelfStorage"', '"@type": "LocalBusiness"')
        self.assertFails('no SelfStorage JSON-LD block')

    def test_mailto_link(self):
        self.edit('index.html', 'mailto:info@', 'mailto:rent@')
        self.assertFails('email rent@gormanministorage.com is shown or linked', 'no mailto: link')

    def test_has_map(self):
        self.edit('index.html', '"hasMap": "https://www.google.com/maps/dir/?api=1&destination=11+', '"hasMap": "https://www.google.com/maps/dir/?api=1&destination=21+')
        self.assertFails('JSON-LD hasMap https://www.google.com/maps/dir/?api=1&destination=21+')

    def test_long_description(self):
        self.edit('index.html', 'Gate access 7 AM–8 PM. Rent online.">', 'Gate access 7 AM–8 PM. Rent your unit online any time.">')
        self.assertFails('the meta description is 178 characters')

    def test_missing_open_graph_tag(self):
        self.edit('index.html', '<meta property="og:image:alt"', '<meta property="og:image:title"')
        self.assertFails('<meta property="og:image:alt"> is missing')

    def test_og_image_size(self):
        self.edit('index.html', '<meta property="og:image:height" content="630">', '<meta property="og:image:height" content="600">')
        self.assertFails('og:image is 1200x630; og:image:width/height say 1200x600')

    def test_og_url(self):
        self.edit('index.html', '<meta property="og:url" content="https://www.gormanministorage.com/">', '<meta property="og:url" content="https://gormanministorage.com/">')
        self.assertFails('og:url https://gormanministorage.com/ and JSON-LD url')

    def test_json_ld_id(self):
        self.edit('index.html', '"@id": "https://www.gormanministorage.com/#business"', '"@id": "#business"')
        self.assertFails('the JSON-LD @id #business is not on the canonical URL')

    def test_json_ld_image_not_on_site(self):
        self.edit('index.html', '"https://www.gormanministorage.com/images/facility-1400.webp"', '"https://www.gormanministorage.com/images/facility-1600.webp"')
        self.assertFails('image https://www.gormanministorage.com/images/facility-1600.webp is not a file on this site')

    def test_json_ld_does_not_parse(self):
        self.edit('index.html', '"telephone": "+1-828-338-8956",', '"telephone": "+1-828-338-8956"')
        self.assertFails('JSON-LD does not parse')

    def test_sitemap_does_not_parse(self):
        self.edit('sitemap.xml', '</urlset>', '</urlset')
        self.assertFails('sitemap.xml does not parse')

    def test_sitemap_without_canonical_url(self):
        self.edit('sitemap.xml', '<loc>https://www.gormanministorage.com/</loc>', '<loc>https://gormanministorage.com/</loc>')
        self.assertFails('does not list the canonical URL https://www.gormanministorage.com/')

    def test_sitemap_bad_lastmod(self):
        self.edit('sitemap.xml', '<lastmod>', '<lastmod>13/')
        self.assertFails('is not a date')


if __name__ == '__main__':
    unittest.main()
