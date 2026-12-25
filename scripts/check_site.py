"""Check that the business facts on the site agree with each other. Standard library only.

Run from the repo root: python3 -I scripts/check_site.py [site-dir]. Exits 1 on any mismatch.
The SelfStorage JSON-LD block in index.html is the reference; these must agree with it:
  - phone: every tel: link and every number shown in index.html and 404.html;
  - address: every copy of the street and "City, ST ZIP" in the visible text, every Google Maps
    link and hasMap (exact house number and ZIP);
  - area served: the town of every areaServed entry ("Woodfin" of "Woodfin, NC") in the visible text;
  - hours: each opens-closes pair shown as "7:00 AM – 8:00 PM", "every day" or "daily" for a
    7-day schedule, and no other time of day in the visible text or the meta descriptions;
  - email: every mailto: link and every address shown.
Share and search metadata: the meta description fits in 160 characters; the Open Graph tags are
all present; canonical, og:url and the JSON-LD url are the same and @id is on that URL; every
JSON-LD and og:image picture is a file on this site, and og:image:width/height are its real size.
sitemap.xml must parse as a sitemap that lists the canonical URL, with valid lastmod dates.
"""
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, unquote_plus

PHONE = re.compile(r'\(\d{3}\)\s?\d{3}-\d{4}|\b\d{3}[-.]\d{3}[-.]\d{4}\b')
TIME = re.compile(r'\b(\d{1,2})(?::(\d{2}))?\s?([AP]M)\b')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
SITEMAP = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
OPEN_GRAPH = ('og:type', 'og:site_name', 'og:locale', 'og:title', 'og:description', 'og:url',
              'og:image', 'og:image:width', 'og:image:height', 'og:image:alt')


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


def image_size(path):
    """(width, height) of a PNG or JPEG file, else None."""
    data = path.read_bytes()
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', data[16:24])
    i = 2 if data[:2] == b'\xff\xd8' else len(data)
    while i + 9 <= len(data) and data[i] == 0xFF:
        marker = data[i + 1]
        if marker == 0xFF:  # fill byte
            i += 1
        elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):  # start of frame
            height, width = struct.unpack('>HH', data[i + 5:i + 9])
            return width, height
        else:
            i += 2 + struct.unpack('>H', data[i + 2:i + 4])[0]
    return None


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
    street, town, region, postal = (a.get(k, '') for k in ('streetAddress', 'addressLocality', 'addressRegion', 'postalCode'))
    city = f'{town}, {region} {postal}'
    for part in (street, city):
        if part not in home.text:
            errors.append(f'index.html: the JSON-LD address "{part}" is not in the visible text')
    # The address is shown more than once: every "<number> <JSON-LD road>" and every "Town, ST ZIP"
    # (a town of as many words as the JSON-LD one) in the text must be the JSON-LD address.
    road = street.partition(' ')[2]
    shown = re.findall(r'\b\d+\w*\s+' + re.escape(road) + r'(?!\w)', home.text) if road else []
    shown += re.findall(r'\b' + r'\S+ ' * town.count(' ') + r'\w+, ' + re.escape(region) + r' \d{5}(?:-\d{4})?\b', home.text)
    errors += [f'index.html: address "{s}" is shown; the JSON-LD address is {street}, {city}'
               for s in shown if s not in (street, city)]
    exact = re.compile(r'(?<!\w)' + re.escape(street.replace(',', '').lower()) + r'(?!\w).*(?<!\w)' + re.escape(postal) + r'(?!\w)')
    for what, link in [('map link', link) for link in home.links] + [('JSON-LD hasMap', biz.get('hasMap', ''))]:
        u = unquote_plus(link).replace(',', '').lower()
        if 'google.com/maps' in u and not exact.search(u):
            errors.append(f'index.html: {what} {link} does not point at {street}, {postal}')
    areas = biz.get('areaServed', [])
    for area in [areas] if isinstance(areas, (str, dict)) else areas:
        name = area.get('name', '') if isinstance(area, dict) else str(area)
        place = name.split(',')[0].strip()
        if not place or not re.search(r'(?<!\w)' + re.escape(place) + r'(?!\w)', home.text):
            errors.append(f'index.html: the JSON-LD areaServed "{name}" is not named in the visible text')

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

    description = home.meta.get('description', '')
    if not 0 < len(description) <= 160:
        errors.append(f'index.html: the meta description is {len(description)} characters; search results cut it after about 160')
    errors += [f'index.html: <meta property="{p}"> is missing' for p in OPEN_GRAPH if not home.meta.get(p)]
    canonical = home.canonical or ''
    if not canonical or not canonical == home.meta.get('og:url') == biz.get('url'):
        errors.append(f'index.html: canonical {canonical}, og:url {home.meta.get("og:url")} and JSON-LD url {biz.get("url")} differ')
    if not canonical or not str(biz.get('@id', '')).startswith(canonical):
        errors.append(f'index.html: the JSON-LD @id {biz.get("@id")} is not on the canonical URL')

    def local(url):
        """The file on this site that an absolute URL on the canonical origin names, if it exists."""
        path = root / unquote(url[len(canonical):]) if canonical and url.startswith(canonical) else None
        return path if path and path.is_file() else None

    images = biz.get('image', [])
    for url in [biz.get('logo', ''), *([images] if isinstance(images, str) else images), home.meta.get('og:image', '')]:
        if not local(url):
            errors.append(f'index.html: image {url} is not a file on this site')
    og_image = local(home.meta.get('og:image', ''))
    if og_image:
        size = image_size(og_image)
        declared = (home.meta.get('og:image:width'), home.meta.get('og:image:height'))
        if size is None:
            errors.append(f'index.html: cannot read the size of og:image {og_image.name}; use a JPEG or PNG')
        elif all(declared) and declared != tuple(map(str, size)):
            errors.append(f'index.html: og:image is {size[0]}x{size[1]}; og:image:width/height say {declared[0]}x{declared[1]}')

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
    print('\n'.join(errors) or 'OK: the JSON-LD phone, address, area served, hours and email match the pages and links; '
                               'share metadata is complete; sitemap.xml is valid')
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
