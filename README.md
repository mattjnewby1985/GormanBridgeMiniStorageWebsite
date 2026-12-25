# Gorman Bridge Mini Storage Website

Static one-page site for https://www.gormanministorage.com, hosted on GitHub Pages (`CNAME`).

- `index.html` contains all markup, CSS and icons inline. It has no build step and no dependencies.
- Rentals, pricing and payments are handled by ccStorage: https://gormancentralgroup.ccstorage.com/find_units
- `images/`: optimized logo (`logo-240.webp`, `logo-480.webp`), facility photo (`facility-800.webp`, `facility-1400.webp`; hero background and Security section), social share image (`og-image.jpg`), and the original logo source PNGs, which the page does not use.
- `favicon.png`, `apple-touch-icon.png`, `robots.txt`, `sitemap.xml`, `404.html`.
- `scripts/`: the checks below. `_config.yml` keeps `scripts/`, this README, `AI_WORKFLOW_STATE.md` and the two logo source PNGs off the published site; the PNGs stay in the repo.

To edit: change `index.html` on a branch and open a pull request, which runs the site checks (see Checks). Merging to `main` republishes the site on GitHub Pages.
Keep the business details (phone, hours, address, area served, email) in sync between the visible text and the JSON-LD block in `<head>`; `scripts/check_site.py` fails when they differ.

## Checks

Run from the repo root before pushing:

- `python3 -I scripts/check_site.py`: the JSON-LD phone, address, hours and email match the visible text, the meta descriptions and the `tel:`, `mailto:` and map links (phone and email on `404.html` too), and the visible text names every JSON-LD `areaServed` town; the meta description fits in 160 characters, the Open Graph tags are complete and the share and JSON-LD images exist at their stated size; `sitemap.xml` parses and lists the canonical URL. Standard library only.
- `python3 -I scripts/test_check_site.py`: tests for that check.
- `node scripts/a11y_check.mjs`: in headless Chromium, keyboard focus is never hidden under the sticky header or the mobile bar, focus rings and hero text meet WCAG contrast, all content is in landmarks, every article has a heading, decorative icons are hidden from screen readers, nothing scrolls sideways and every mobile bar button fits on screen. Needs Playwright (preinstalled in cloud sessions; otherwise `npm i -g playwright && npx playwright install chromium`).
- `npx --yes -p vnu-jar@26.12.22 vnu --Werror index.html 404.html`: HTML validation (needs Java 11+); it should print nothing.

On every pull request, `.github/workflows/site-checks.yml` runs `check_site.py`, its tests and vnu (the version pinned in `VNU_VERSION`; bump it here too).
