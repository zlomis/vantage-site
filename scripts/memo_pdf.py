"""Print the FDA memo page to a PDF with the site's print styles.
python3 scripts/memo_pdf.py OUT.pdf [BASE_URL]"""
import asyncio, sys
from playwright.async_api import async_playwright
OUT = sys.argv[1]
BASE = sys.argv[2] if len(sys.argv) > 2 else 'http://127.0.0.1:8832/'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1200, 'height': 900})
        await pg.goto(BASE + 'insights/fda-data-from-kazakhstan/', wait_until='load')
        await pg.evaluate('document.fonts.ready')
        h = await pg.evaluate('document.body.scrollHeight')
        for y in range(0, h, 700):
            await pg.evaluate(f'window.scrollTo(0,{y})'); await pg.wait_for_timeout(60)
        # links must point to the live site, not the local server the page is printed from
        await pg.evaluate("document.querySelectorAll('a[href]').forEach(a => { if (a.origin === location.origin) a.href = 'https://vantage-ct.com' + a.pathname + a.hash; })")
        await pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        await pg.pdf(path=OUT, format='Letter', print_background=False, display_header_footer=True,
                     header_template='<span></span>',
                     footer_template='<div style="width:100%;font-size:8px;color:#5B6478;padding:0 12mm;display:flex;justify-content:space-between;font-family:sans-serif"><span>Vantage Clinical Solutions, vantage-ct.com</span><span><span class="pageNumber"></span> of <span class="totalPages"></span></span></div>',
                     margin={'top': '14mm', 'bottom': '16mm', 'left': '12mm', 'right': '12mm'})
        await b.close()
asyncio.run(main())
