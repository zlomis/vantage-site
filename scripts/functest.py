"""Interaction checks on the preview build: menu, sorting, timeline, filters, feasibility form, newsletter, print.
python3 scripts/functest.py"""
import asyncio
from playwright.async_api import async_playwright
B = 'http://127.0.0.1:8831/'
results = []
def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        errs = []
        # Phone menu
        ctx = await b.new_context(viewport={'width': 390, 'height': 800})
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(B + 'index.html')
        await pg.click('.nav-toggle')
        ok('menu opens', await pg.get_attribute('.nav-toggle', 'aria-expanded') == 'true')
        ok('menu locks scroll', await pg.evaluate("getComputedStyle(document.documentElement).overflow === 'hidden' || getComputedStyle(document.body).overflow === 'hidden'"))
        await pg.keyboard.press('Escape')
        ok('menu closes on Escape', await pg.get_attribute('.nav-toggle', 'aria-expanded') == 'false')
        await pg.click('.nav-toggle')
        await pg.click('#menu a[href*="first-in-human"]')
        await pg.wait_for_load_state('load')
        ok('menu link opens First-in-Human', 'first-in-human' in pg.url, pg.url)
        await ctx.close()

        ctx = await b.new_context(viewport={'width': 1440, 'height': 900})
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        # Sorting on Why Kazakhstan
        await pg.goto(B + 'why-kazakhstan/index.html')
        first = lambda: pg.evaluate("[...document.querySelectorAll('[data-rows] .crow .n')].map(n => n.textContent)")
        before = await first()
        await pg.click('[data-sort="start"]')
        after = await first()
        ok('sort by time puts Kazakhstan and Australia first', set(after[:2]) == {'Kazakhstan', 'Australia'}, after[:3])
        ok('sort by time puts Brazil last before or near the end', after.index('Brazil') >= 12, after[-3:])
        ok('sort state announced', (await pg.text_content('[data-sort-status]')).strip() != '')
        await pg.click('[data-sort="cost"]')
        ok('sort by cost restores order', await first() == before)
        # Timeline on How It Works
        await pg.goto(B + 'how-it-works/index.html')
        cases = await pg.query_selector_all('[data-case]')
        if cases:
            await cases[0].click()
            cap0 = await pg.text_content('[data-caption]')
            await cases[-1].click()
            cap1 = await pg.text_content('[data-caption]')
            ok('timeline cases switch', cap0 != cap1, f'{cap0[:40]} | {cap1[:40]}')
        else:
            ok('timeline cases present', False)
        # Filters on Track Record
        await pg.goto(B + 'track-record/index.html')
        vis = lambda: pg.evaluate("[...document.querySelectorAll('[data-status]')].filter(r => !r.hidden && r.offsetParent !== null).length")
        total = await vis()
        await pg.click('[data-pick="rec"]') if await pg.query_selector('[data-pick="rec"]') else None
        rec = await vis()
        ok('status filter narrows the list', 0 < rec < total, f'{total} -> {rec}')
        sel = await pg.query_selector('select[data-key]')
        if sel:
            opts = await pg.evaluate("[...document.querySelector('select[data-key]').options].map(o => o.value)")
            await pg.select_option('select[data-key]', opts[1])
        await pg.click('[data-reset]') if await pg.query_selector('[data-reset]:not([hidden])') else None
        ok('clear filters restores all studies', await vis() == total, str(await vis()))
        # Feasibility form
        await pg.goto(B + 'contact/index.html')
        await pg.click('.ff-step.on [data-next]')
        inv = await pg.evaluate("document.querySelectorAll('.ff-step.on [aria-invalid=true]').length")
        ok('step 1 blocks empty required fields', inv > 0, str(inv))
        ok('error summary shown', (await pg.evaluate("(document.querySelector('.ff-status')||{}).textContent || ''")).strip() != '')
        first_sel = await pg.query_selector('.ff-step.on select')
        opts = await pg.evaluate("[...document.querySelector('.ff-step.on select').options].map(o => o.value)")
        await first_sel.select_option(opts[1])
        await pg.fill('.ff-step.on input[type=text]', 'MASH')
        await pg.click('.ff-step.on [data-next]')
        step = await pg.evaluate("[...document.querySelectorAll('.ff-step')].findIndex(s => s.classList.contains('on'))")
        ok('step 1 continues when filled', step == 1, str(step))
        await pg.click('.ff-step.on [data-back]')
        step = await pg.evaluate("[...document.querySelectorAll('.ff-step')].findIndex(s => s.classList.contains('on'))")
        ok('back returns to step 1', step == 0, str(step))
        # Newsletter in preview
        await pg.goto(B + 'insights/index.html')
        await pg.fill('form[data-newsletter] input[type=email]', 'test@example.com')
        await pg.click('form[data-newsletter] [type=submit]')
        msg = await pg.text_content('form[data-newsletter] .nl-status')
        ok('newsletter shows the preview message', bool(msg and msg.strip()), (msg or '')[:80])
        # Print opens the FAQ
        await pg.goto(B + 'how-it-works/index.html')
        await pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        ok('print opens every FAQ answer', await pg.evaluate("[...document.querySelectorAll('details')].every(d => d.open)"))
        await pg.evaluate("window.dispatchEvent(new Event('afterprint'))")
        ok('after print the FAQ closes again', await pg.evaluate("[...document.querySelectorAll('details')].every(d => !d.open)"))
        await ctx.close(); await b.close()
        ok('no JavaScript errors', not errs, '; '.join(errs[:3]))
    for name, good, extra in results:
        print(('PASS ' if good else 'FAIL ') + name + (f'  [{extra}]' if extra else ''))
    print(sum(1 for r in results if not r[1]), 'failure(s)')
asyncio.run(main())
