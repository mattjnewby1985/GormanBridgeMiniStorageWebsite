# Project State

## Objective
Replace the ccStorage redirect on www.gormanministorage.com with a real, indexable marketing site; ccStorage remains the system for pricing, rentals and payments.

## Current State
Live on GitHub Pages from `main` (PRs #1–#3 merged 2026-11-12). Owner verified all links and map on the live site (2026-11-12).
2026-12-24: branch `claude/hopeful-turing-ltlerz` adds accessibility fixes, metadata and site checks; not merged when written. Merging it deploys them.
2026-12-25: the same branch (PR #4) applies or records the owner's decisions of 2026-12-25; a tag such as (E4) names the decisions answer. Not merged when written.

## Confirmed
- Units: 5x10, 10x10, 10x20; 3 car/small-trailer parking spaces (e.g. 6x10 utility trailer)
- Gate: automatic, 7:00 AM – 8:00 PM, 7 days; shut outside those hours, so the access copy and JSON-LD hours are right (E2)
- Security: multiple cameras with live alerts to management; the copy claims no more (E1)
- Pricing lives only on ccStorage, never on the site
- Contact: tap-to-call (828) 338-8956 and info@gormanministorage.com, which someone reads: keep it (E3); no contact form
- Pay My Bill: a logged-out tenant logs in at the link and can pay, so the link stays (E4)
- Area: Woodfin and Asheville; Asheville stays the postal city (E9)
- The ccStorage subdomain `gormancentralgroup` stays as it is (E11)
- Meta description without "self" (159 characters) confirmed; the title keeps "Drive-Up Self Storage" (G3 item 12)

## Changes
- `index.html`: single page, inline CSS + SVG icons, no dependencies or build step. Meta/Open Graph tags, `SelfStorage` JSON-LD, Google Maps embed, directions, Google Business Profile link, sticky mobile Call/Rent/Pay bar
- Links: Rent `https://gormancentralgroup.ccstorage.com/find_units`; Pay My Bill `https://gormancentralgroup.ccstorage.com/payment-methods/new`
- Removed HTML5 UP template, jQuery, Font Awesome, placeholder images (~3.5 MB)
- Added facility photo (`images/facility-800.webp`, `facility-1400.webp`, EXIF stripped), WebP logo, favicon, apple-touch-icon, `images/og-image.jpg`, `robots.txt`, `sitemap.xml`, `404.html`
- `_config.yml` excludes this file, README, `scripts/` and the two unused logo source PNGs from the published site
- 2026-12-24 branch:
  - Keyboard focus: `scroll-padding` keeps the focused control and its ring clear of the sticky header and the mobile bar (WCAG 2.2 SC 2.4.11); button focus ring is navy, yellow only on the dark hero
  - Mobile bar is a `nav` landmark; unit sizes are `h3`; decorative icons are `aria-hidden`; hero quick list is white (5.1:1 or better over the photo)
  - Metadata: `og:site_name`, `og:locale`, `og:image` size and alt; JSON-LD `@id`, `hasMap` and an image list led by the facility photo; meta description 159 characters; sitemap `lastmod` 2026-12-24
  - `scripts/check_site.py` (tests: `test_check_site.py`) fails when the JSON-LD phone, address, hours or email drift from the pages, or the share metadata or sitemap break; `scripts/a11y_check.mjs` checks focus, contrast, landmarks and headings in headless Chromium. Commands in README
- 2026-12-25 (same branch):
  - Security card: "Multiple cameras monitor the facility, and management receives live alerts." (E1)
  - Location & hours opens "Serving Woodfin and Asheville."; JSON-LD `areaServed` Woodfin, NC and Asheville, NC; the meta description has no room for Woodfin (E9)
  - Phone bar: Call / Rent / Pay; Pay is the same Pay My Bill link; narrower side padding so the three fit at 320 px (E10)
  - `_config.yml` excludes `images/GormanBridgeMiniStorageLogoVersion2.png` and `…Transparent.png`; both stay in the repo and its history (E12)
  - `.github/workflows/site-checks.yml`: pull requests only; runs `check_site.py`, its tests and vnu 26.12.22 with `--Werror` (E7)
  - `check_site.py` also fails when an `areaServed` town is not in the visible text; `a11y_check.mjs` also fails on sideways scroll or a mobile bar button off screen; sitemap `lastmod` 2026-12-25

## Verification
- Playwright render at 1280px and iPhone 13: no console errors, no horizontal scroll; JSON-LD parses
- Owner confirmed all links and map on the live site
- 2026-12-24 branch: `check_site.py` OK, 30 tests OK, `a11y_check.mjs` OK (it fails the previous page), vnu no messages, axe 0 violations at 320–1280 px; full-page renders unchanged apart from the hero list colour
- 2026-12-25: `check_site.py` OK, 31 tests OK (Python 3.13 and 3.12), `a11y_check.mjs` OK (its bar check fails the three-button bar before the padding fix), vnu no messages, axe 0 violations at 320, 390, 820 and 1280 px; a Jekyll 3.10.0 build publishes the same files minus the two PNGs, and not `.github/`
- Not re-checked: the cloud session's network cannot reach the live site, public DNS or Google, so HTTPS enforcement, the bare-domain redirect, mail (MX) records and the ccStorage links need a session with that access or the owner; the owner has since confirmed the mail (E3) and the Pay My Bill link (E4)

## Unresolved (owner)
- Google Search Console: verify as a domain property with one DNS TXT record at the registrar (covers www and the bare domain), then submit `/sitemap.xml` (E6)
- Google Business Profile: owner sets Website = https://www.gormanministorage.com/ and hours = 7 AM–8 PM daily (E6)
- More photos (gate and keypad, parking spaces, an open unit): owner shoots them on the next site visit, daylight, landscape, no plates or faces; a session resizes them, strips EXIF and adds them (E8)
- Settings > Pages: owner checks Enforce HTTPS is on and types the bare domain in a browser; if it does not reach www, add GitHub Pages' apex A records at the registrar (E5)
- `main` protection (E7): the owner's clean-up script requires a pull request on `main` (no approvals, admins included); check Settings > Branches after it runs. Optionally make the "Site checks" job required once it has run on a PR

## Constraints
- Phone/hours/address/area served/email appear in both visible text and the JSON-LD in `index.html` `<head>`; change both together and run `python3 -I scripts/check_site.py`
- Do not remove `CNAME` (custom domain)
- Anything pushed to `main` deploys automatically

## Relevant Files
- `index.html`, `images/`, `README.md`, `CNAME`, `sitemap.xml`, `_config.yml`, `scripts/`, `.github/workflows/site-checks.yml`

## Next Step
PR #4's title and body were rewritten on 2026-12-25 to cover the 12-25 changes with their answer tags and the 31 tests. Once its Site checks job passes on the branch head, a session marks the draft ready for review (a draft cannot be merged).
Owner: then review and merge PR #4 (merging deploys), check `main` protection after the clean-up script runs, then add the Search Console TXT record and submit the sitemap.
