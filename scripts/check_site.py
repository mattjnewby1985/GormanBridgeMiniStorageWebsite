"""Check that the business facts on the site agree with each other. Standard library only.

Run from the repo root: python3 -I scripts/check_site.py [site-dir]. Exits 1 on any mismatch.
The SelfStorage JSON-LD block in index.html is the reference; these must agree with it:
  - phone: every tel: link and every number shown in index.html and 404.html;
  - address: the street and "City, ST ZIP" in the visible text, and every Google Maps link;
  - hours: each opens-closes pair shown as "7:00 AM – 8:00 PM", "every day" or "daily" for a
    7-day schedule, and no other time of day in the visible text or the meta descriptions;
  - email: every mailto: link and every address shown.
sitemap.xml must parse as a sitemap that lists the canonical URL, with valid lastmod dates.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote_plus

PHONE = re.compile(r'\(\d{3}\)\s?\d{3}-\d{4}|\b\d{3}[-.]\d{3}[-.]\d{4}\b')
TIME = re.compile(r'\b(\d{1,2})(?::(\d{2}))?\s?([AP]M)\b')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
SITEMAP = '{http://www.sitemaps.org/schemas/sitemap/0.9}'


class Page(HTMLParser):
    """Visible body text, href/src targets, meta content and JSON-LD blocks of one HTML file."""

    def __init__(self, path):
        super().__init__()
        self.name, self.text, self.links, self.meta, self.ld, self.canonical = path.name, [], [], {}, [], None
        self._body, self._in, self._buf = False, None, []
        self.feed(path.read_text(encoding='utf-8'))
        self.close()
        self.text = re.sub(r'\s+', ' ', ' '.join(self.text))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'body':
            self._body = True
        elif tag in ('script', 'style'):
            self._in, self._buf = ('ld' if a.get('type') == 'application/ld+json' else 'raw'), []
        elif tag == 'meta' and a.get('content') is not None:
            self.meta[a.get('name') or a.get('property')] = a['content']
        elif tag == 'link' and a.get('rel') == 'canonical':
            self.canonical = a.get('href')
        self.links += [a[k] for k in ('href', 'src') if a.get(k)]

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            if self._in == 'ld':
                try:
                    self.ld.append(json.loads(''.join(self._buf)))
                except ValueError as e:
                    raise ValueError(f'{self.name}: JSON-LD does not parse: {e}') from None
            self._in = None

    def handle_data(self, data):
        if self._in == 'ld':
            self._buf.append(data)
        elif self._in is None and self._body:
            self.text.append(data)


def minutes(hhmm):
    """'20:00' or '20:00:00' -> minutes after midnight."""
    h, m = map(int, hhmm.split(':')[:2])
    return h * 60 + m


def clock(hhmm):
    """'20:00' -> '8:00 PM'."""
    h, m = divmod(minutes(hhmm), 60)
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def digits(phone):
    return re.sub(r'\D', '', phone)[-10:]


def check(root):
    home, missing = Page(root / 'index.html'), Page(root / '404.html')
    biz = next((d for d in home.ld if d.get('@type') == 'SelfStorage'), None)
    if biz is None:
        return ['index.html: no SelfStorage JSON-LD block']
    errors = []

    tel = biz.get('telephone', '')
    for page in (home, missing):
        errors += [f'{page.name}: link {link} is not the JSON-LD telephone {tel}'
                   for link in page.links if link.startswith('tel:') and digits(link) != digits(tel)]
        errors += [f'{page.name}: phone {shown} is shown; the JSON-LD telephone is {tel}'
                   for shown in PHONE.findall(page.text) if digits(shown) != digits(tel)]
    if not PHONE.search(home.text):
        errors.append('index.html: no phone number is shown')

    a = biz.get('address', {})
    street, postal = a.get('streetAddress', ''), a.get('postalCode', '')
    for part in (street, f"{a.get('addressLocality')}, {a.get('addressRegion')} {postal}"):
        if part not in home.text:
            errors.append(f'index.html: the JSON-LD address "{part}" is not in the visible text')
    for link in home.links:
        u = unquote_plus(link).replace(',', '').lower()
        if 'google.com/maps' in u and (street.replace(',', '').lower() not in u or postal not in u):
            errors.append(f'index.html: map link {link} does not point at {street}, {postal}')

    allowed = set()
    for spec in biz.get('openingHoursSpecification', []):
        shown = f"{clock(spec['opens'])} – {clock(spec['closes'])}"
        if shown not in home.text:
            errors.append(f'index.html: the JSON-LD hours "{shown}" are not in the visible text')
        days = spec.get('dayOfWeek', [])
        if len(set([days] if isinstance(days, str) else days)) == 7 and not re.search(r'\b(every day|daily)\b', home.text, re.I):
            errors.append('index.html: the JSON-LD hours cover 7 days; the visible text never says "every day" or "daily"')
        allowed |= {minutes(spec['opens']), minutes(spec['closes'])}
    texts = {'visible text': home.text, **{f'meta {k}': v for k, v in home.meta.items() if k and 'description' in k}}
    for where, text in texts.items():
        for h, m, ampm in TIME.findall(text):
            if int(h) % 12 * 60 + int(m or 0) + (720 if ampm == 'PM' else 0) not in allowed:
                errors.append(f'index.html {where}: "{h}{":" + m if m else ""} {ampm}" is not a JSON-LD opening or closing time')

    email = biz.get('email', '').lower()
    for page in (home, missing):
        found = {link[7:].split('?')[0].lower() for link in page.links if link.startswith('mailto:')}
        found |= {e.lower() for e in EMAIL.findall(page.text)}
        errors += [f'{page.name}: email {e} is shown or linked; the JSON-LD email is {email or "missing"}'
                   for e in sorted(found - {email})]
    if email and f'mailto:{email}' not in (link.lower() for link in home.links):
        errors.append(f'index.html: no mailto: link for the JSON-LD email {email}')

    try:
        urlset = ET.parse(root / 'sitemap.xml').getroot()
    except (ET.ParseError, OSError) as e:
        return errors + [f'sitemap.xml does not parse: {e}']
    if urlset.tag != SITEMAP + 'urlset':
        errors.append(f'sitemap.xml: the root element is {urlset.tag}, not a sitemap urlset')
    if home.canonical not in [(u.findtext(SITEMAP + 'loc') or '').strip() for u in urlset.iter(SITEMAP + 'url')]:
        errors.append(f'sitemap.xml does not list the canonical URL {home.canonical}')
    for lastmod in urlset.iter(SITEMAP + 'lastmod'):
        try:
            date.fromisoformat((lastmod.text or '').strip()[:10])
        except ValueError:
            errors.append(f'sitemap.xml: lastmod "{lastmod.text}" is not a date')
    return errors


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    try:
        errors = check(root)
    except (OSError, ValueError) as e:
        errors = [str(e)]
    print('\n'.join(errors) or 'OK: the JSON-LD phone, address, hours and email match the pages and links; sitemap.xml is valid')
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
