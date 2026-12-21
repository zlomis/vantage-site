# Vantage Clinical Solutions website: build source

The live site, https://vantage-ct.com, is served by GitHub Pages from the `main` branch of this repository. `main` holds only the built pages. This `source` branch holds what they are built from.

## Layout

- `src/pages/`: Each page's body (`name.html`) and head (`name.head.html`). `src/pages.json` lists the pages.
- `src/partials/`: Header and footer shared by every page.
- `src/static/`: Copied as is (CSS, JavaScript, fonts, images, robots.txt).
- `src/data/registry.json`: ClinicalTrials.gov figures, rewritten each month (see below).
- `src/data/curation.json`: Hand-kept choices for those figures: the 12 companies, therapeutic areas, short study titles and map positions.
- `src/build.py`, `src/registry.py`: The build. Pages use `{{REG:name}}` for registry figures, `{{L:page}}` for links and `{{A:file}}` for assets.
- `scripts/`: Checks and the registry refresh.
- `materials/`: PDFs made from site pages for use elsewhere, such as the FDA memo for the data room (printed with `scripts/memo_pdf.py`).

## Building and publishing

```
python3 src/build.py              # preview/ (relative links) and site/ (for GitHub Pages)
python3 src/build.py prod         # site/ only
python3 scripts/check_static.py   # links, anchors and the house copy rules
```

To publish, copy `site/` over `main`, keeping `CNAME`, `.github/`, `email/` and `vantage-logo-white.png` (the last two are used by the team's email signatures).

The browser checks (`qa_browser.py`, `functest.py`, `axe_run.py`, `print_test.py`) use Playwright and expect `preview/` served at http://127.0.0.1:8831/ and `site/` at http://127.0.0.1:8832/.

Names that must stay off the site are not listed in this public repository. Set `VANTAGE_PRIVATE_TERMS` to a regular expression of them (the list is in the team's private project notes) when running `check_static.py`.

## Monthly registry refresh

`.github/workflows/registry-refresh.yml` on `main` runs on the 1st of each month, and on demand from the Actions tab ("Run workflow"). It:

1. Runs `scripts/registry_refresh.py`, which reads the ClinicalTrials.gov API and rewrites `src/data/registry.json` on this branch.
2. Rebuilds the site, runs `check_static.py` and publishes the result to `main`.

If the new figures look wrong (a large jump or drop, or an incomplete answer from the API), nothing changes and the workflow opens an issue in this repository instead.

New studies from the 12 companies appear automatically. Their therapeutic area comes from the rules in `curation.json`, and an open study is listed under its registry acronym or brief title. To give one a better title or area, add it to `curation.json`.

## Rules for edits

- Edit pages here, then rebuild and publish. Edits made directly on `main` are overwritten by the next monthly refresh.
- When a page changes, set its `modified` date in `pages.json`, for the sitemap.
- House style: American English; no en or em dashes; "$", not "USD"; a capital letter after a colon; Title Case headings; no letter-spacing. `check_static.py` checks these.
