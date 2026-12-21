"""axe-core on every preview page at 1440 and 390 px. python3 scripts/axe_run.py"""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright
WORK = Path(__file__).resolve().parent.parent
AXE = (WORK / 'vendor/node_modules/axe-core/axe.min.js').read_text()
PAGES = sorted(str(p.relative_to(WORK / 'preview')) for p in (WORK / 'preview').rglob('*.html') if 'early-phase' not in str(p))  # the stub only redirects
async def main():
    found = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for w in (1440, 390):
            ctx = await b.new_context(viewport={'width': w, 'height': 900}, reduced_motion='reduce')
            pg = await ctx.new_page()
            for path in PAGES:
                await pg.goto('http://127.0.0.1:8831/' + path, wait_until='load')
                await pg.evaluate('document.fonts.ready')
                await pg.add_script_tag(content=AXE)
                res = await pg.evaluate("""async () => { const r = await axe.run(document, {resultTypes: ['violations']});
                    return r.violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, t: v.nodes.slice(0,3).map(x => x.target.join(' ') + ' :: ' + (x.failureSummary||'').split('\\n')[1])})); }""")
                for v in res: found.append([path, w, v])
            await ctx.close()
        await b.close()
    for f in found: print(json.dumps(f)[:600])
    print(len(found), 'violation group(s)')
asyncio.run(main())
