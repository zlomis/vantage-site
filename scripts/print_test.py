import asyncio, sys
from playwright.async_api import async_playwright
PAGES=sys.argv[1:] or ['insights/fda-data-from-kazakhstan/index.html','how-it-works/index.html','index.html','team/index.html']
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        pg=await b.new_page()
        for path in PAGES:
            await pg.goto('http://127.0.0.1:8831/'+path, wait_until='load')
            await pg.evaluate('document.fonts.ready')
            await pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
            name=path.replace('/index.html','').replace('/','__').replace('.html','') or 'home'
            await pg.pdf(path=f'/tmp/print/{name}.pdf', format='Letter', print_background=False)
            print(name)
        await b.close()
asyncio.run(main())
