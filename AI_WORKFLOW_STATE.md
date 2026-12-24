# Project State

## Objective
Replace the ccStorage redirect on www.gormanministorage.com with a real, indexable marketing site; ccStorage remains the system for pricing, rentals and payments.

## Current State
Live on GitHub Pages from `main` (PRs #1–#3 merged 2026-11-12). Owner verified all links and map on the live site (2026-11-12).
2026-12-24: branch `claude/hopeful-turing-ltlerz` adds accessibility fixes, metadata and site checks; not merged when written. Merging it deploys them.

## Confirmed
- Units: 5x10, 10x10, 10x20; 3 car/small-trailer parking spaces (e.g. 6x10 utility trailer)
- Gate: automatic, 7:00 AM – 8:00 PM, 7 days
- Security: multiple cameras with live alerts to management
- Pricing lives only on ccStorage, never on the site
- Contact: tap-to-call (828) 338-8956 and info@gormanministorage.com; no contact form

## Changes
- `index.html`: single page, inline CSS + SVG icons, no dependencies or build step. Meta/Open Graph tags, `SelfStorage` JSON-LD, Google Maps embed, directions, Google Business Profile link, sticky mobile Call/Rent bar
- Links: Rent `https://gormancentralgroup.ccstorage.com/find_units`; Pay My Bill `https://gormancentralgroup.ccstorage.com/payment-methods/new`
- Removed HTML5 UP template, jQuery, Font Awesome, placeholder images (~3.5 MB)
- Added facility photo (`images/facility-800.webp`, `facility-1400.webp`, EXIF stripped), WebP logo, favicon, apple-touch-icon, `images/og-image.jpg`, `robots.txt`, `sitemap.xml`, `404.html`
- `_config.yml` excludes this file, README and `scripts/` from the published site
- 2026-12-24 branch:
  - Keyboard focus: `scroll-padding` keeps the focused control and its ring clear of the sticky header and the mobile bar (WCAG 2.2 SC 2.4.11); button focus ring is navy, yellow only on the dark hero
  - Mobile bar is a `nav` landmark; unit sizes are `h3`; decorative icons are `aria-hidden`; hero quick list is white (5.1:1 or better over the photo)
  - Metadata: `og:site_name`, `og:locale`, `og:image` size and alt; JSON-LD `@id`, `hasMap` and an image list led by the facility photo; meta description 159 characters; sitemap `lastmod` 2026-12-24
  - `scripts/check_site.py` (tests: `test_check_site.py`) fails when the JSON-LD phone, address, hours or email drift from the pages, or the share metadata or sitemap break; `scripts/a11y_check.mjs` checks focus, contrast, landmarks and headings in headless Chromium. Commands in README

## Verification
- Playwright render at 1280px and iPhone 13: no console errors, no horizontal scroll; JSON-LD parses
- Owner confirmed all links and map on the live site
- 2026-12-24 branch: `check_site.py` OK, 23 tests OK, `a11y_check.mjs` OK (it fails the previous page), vnu no messages, axe 0 violations at 320–1280 px; full-page renders unchanged apart from the hero list colour
- Not re-checked: the cloud session's network cannot reach the live site, public DNS or Google, so HTTPS enforcement, the bare-domain redirect, mail (MX) records and the ccStorage links need a session with that access or the owner

## Unresolved (owner)
- Google Search Console: verify domain, submit `/sitemap.xml`
- Google Business Profile: Website field = domain; hours = 7 AM–8 PM daily
- More photos: gate/keypad, parking spaces
- Better Pay My Bill target if ccStorage has a general tenant login/payment URL
- Settings > Pages: Enforce HTTPS on; the bare domain reaches www
- The unreferenced logo source PNGs in `images/` are published (one carries editing metadata): keep or remove
- Optional: run the checks on pull requests in GitHub Actions; require PRs on `main`

## Constraints
- Phone/hours/address/email appear in both visible text and the JSON-LD in `index.html` `<head>`; change both together and run `python3 -I scripts/check_site.py`
- Do not remove `CNAME` (custom domain)
- Anything pushed to `main` deploys automatically

## Relevant Files
- `index.html`, `images/`, `README.md`, `CNAME`, `sitemap.xml`, `_config.yml`, `scripts/`

## Next Step
Owner: review and merge the 2026-12-24 branch (merging deploys), then set up Google Search Console and submit the sitemap.
