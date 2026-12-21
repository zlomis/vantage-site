"""Browser checks on the preview build (served at http://127.0.0.1:8831/).
python3 scripts/qa_browser.py [--shots]
Reports console errors, sideways scrolling, header fit, comparison row heights and vertical whitespace per section."""
import json, sys, asyncio
from pathlib import Path
from playwright.async_api import async_playwright

BASE = 'http://127.0.0.1:8831/'
WORK = Path(__file__).resolve().parent.parent
PAGES = sorted(str(p.relative_to(WORK / 'preview')) for p in (WORK / 'preview').rglob('*.html') if 'early-phase' not in str(p))  # the stub only redirects
WIDTHS = [1440, 1280, 1100, 1024, 820, 390, 360]
SHOTS = '--shots' in sys.argv
OUT = Path('/tmp/shots'); OUT.mkdir(exist_ok=True)

MEASURE = r"""
() => {
  const out = {overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth, gaps: [], rows: [], header: null};
  const vis = el => { const s = getComputedStyle(el); return s.display !== 'none' && s.visibility !== 'hidden' && el.getClientRects().length; };
  const contentBox = sec => {
    let top = Infinity, bottom = -Infinity;
    const walker = document.createTreeWalker(sec, NodeFilter.SHOW_ELEMENT);
    while (walker.nextNode()) {
      const el = walker.currentNode;
      if (!vis(el)) continue;
      const tag = el.tagName;
      const leaf = !el.children.length || ['IMG','SVG','VIDEO','IFRAME','BUTTON','INPUT','SELECT','TEXTAREA','svg'].includes(tag);
      const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      if (!(leaf || hasText)) continue;
      if (el.closest('.bg')) continue;           // photo backgrounds are decoration
      const r = el.getBoundingClientRect();
      if (r.height < 1 || r.width < 1) continue;
      top = Math.min(top, r.top); bottom = Math.max(bottom, r.bottom);
    }
    return {top, bottom};
  };
  const secs = [...document.querySelectorAll('main > section, main > article, main > div > section, footer.site-footer')];
  for (const s of secs) {
    const r = s.getBoundingClientRect(); const c = contentBox(s);
    if (!isFinite(c.top)) continue;
    out.gaps.push({cls: s.className || s.tagName.toLowerCase(), id: s.id || '', h: Math.round(r.height),
      top: Math.round(c.top - r.top), bottom: Math.round(r.bottom - c.bottom), content: Math.round(c.bottom - c.top)});
  }
  document.querySelectorAll('.ctable .crow:not(.head)').forEach(r => out.rows.push([r.querySelector('.n').textContent, Math.round(r.getBoundingClientRect().height)]));
  const h = document.querySelector('.site-header');
  if (h) {
    const links = [...h.querySelectorAll('nav a')].filter(vis);
    const tops = new Set(links.map(a => Math.round(a.getBoundingClientRect().top)));
    out.header = {h: Math.round(h.getBoundingClientRect().height), navRows: tops.size, tight: h.classList.contains('tight'),
      overflowing: [...h.querySelectorAll('nav a, .hdr-cta, .brand')].filter(vis).some(a => a.getBoundingClientRect().right > innerWidth + 0.5)};
    out.header.wrapped = links.filter(a => a.getBoundingClientRect().height > 40).map(a => a.textContent);
  }
  return out;
}
"""

async def main():
    report = {'errors': [], 'overflow': [], 'header': [], 'rows': [], 'gaps': []}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for w in WIDTHS:
            ctx = await b.new_context(viewport={'width': w, 'height': 900}, device_scale_factor=1, reduced_motion='reduce')
            page = await ctx.new_page()
            errs = []
            page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: errs.append(str(e)))
            for path in PAGES:
                errs.clear()
                await page.goto(BASE + path, wait_until='load')
                await page.evaluate('document.fonts.ready')
                await page.evaluate('window.scrollTo(0, document.body.scrollHeight)'); await page.wait_for_timeout(120)
                await page.evaluate('window.scrollTo(0, 0)'); await page.wait_for_timeout(80)
                m = await page.evaluate(MEASURE)
                real = [e for e in errs if 'plausible' not in e and 'vimeo' not in e.lower()]
                if real: report['errors'].append([path, w, real[:3]])
                if m['overflow'] > 0: report['overflow'].append([path, w, m['overflow']])
                hd = m['header']
                if hd and (hd['navRows'] > 1 or hd['overflowing'] or hd['wrapped']): report['header'].append([path, w, hd])
                if m['rows'] and w > 960:
                    hs = [h for _, h in m['rows']]; lo = min(hs)
                    tall = [r for r in m['rows'] if r[1] > lo + 6]
                    if tall: report['rows'].append([path, w, lo, tall])
                lim = 120 if w > 900 else 84
                for g in m['gaps']:
                    if g['top'] > lim or g['bottom'] > lim:
                        report['gaps'].append([path, w, g])
                if SHOTS and w in (1440, 390):
                    name = path.replace('/index.html', '').replace('.html', '').replace('/', '__') or 'home'
                    await page.screenshot(path=str(OUT / f'{name}-{w}.jpg'), full_page=True, type='jpeg', quality=55)
            await ctx.close()
        await b.close()
    for k, v in report.items():
        print(f'== {k}: {len(v)}')
        for item in v: print('  ', json.dumps(item))
    json.dump(report, open('/tmp/qa_browser.json', 'w'), indent=1)

asyncio.run(main())
