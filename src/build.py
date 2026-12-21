"""Vantage Clinical site build.
python3 src/build.py        -> preview/ (relative links, for previews) and site/ (root links, for GitHub Pages)
python3 src/build.py prod   -> site/ only (what the monthly registry refresh runs)"""
import json, re, shutil, sys, datetime
from pathlib import Path
import registry
SRC = Path(__file__).parent
WORK = SRC.parent
DOMAIN = 'https://vantage-ct.com'
BUILD_DATE = datetime.date.today().isoformat()  # footer year
SITE_DATE = '2026-12-21'  # sitemap date for pages without their own "modified" in pages.json
PREVIEW_NOTE = ('A preview of the Vantage Clinical Solutions website, a multi-page site about running clinical trials in Kazakhstan. '
                'Pages cover cost and timelines, how the service works, regulation and FDA acceptance, the track record of trials with sites in Kazakhstan, '
                'the team, insights and a feasibility request form. Light editorial design with photo heroes of hospitals in Astana.')
# Plausible (cookie-free) on the live site only; custom events are sent from site.js
# Search engine ownership checks, added to the live home page only. Removing a tag un-verifies that owner.
SITE_VERIFICATION = ['<meta name="google-site-verification" content="UP-32yg16qvCWEWMZdphBJB5nc3dvBycxtagMQALERw">',  # Google Search Console
                     '<meta name="msvalidate.01" content="D880DA9E4B1CAAB4B8E9564CA18963C1">']  # Bing Webmaster Tools
USE_ANALYTICS = False  # turn on once a Plausible account exists for vantage-ct.com, and restore its lines in the privacy policy
ANALYTICS = ('<script defer data-domain="vantage-ct.com" src="https://plausible.io/js/script.js"></script>\n'
             '<script>window.plausible=window.plausible||function(){(window.plausible.q=window.plausible.q||[]).push(arguments)}</script>')
REDIRECTS = {  # old paths -> new pages, live site only
    'newsletter.html': 'insights#newsletter',
}
pages = json.loads((SRC / 'pages.json').read_text())
REG = registry.values(SRC / 'data')  # ClinicalTrials.gov figures for {{REG:...}} placeholders
REG_PAGES = {'home', 'cro-partners', 'why-kazakhstan', 'track-record', 'sources'}  # pages that show them
header_t = (SRC / 'partials/header.html').read_text().rstrip('\n')
footer_t = (SRC / 'partials/footer.html').read_text().rstrip('\n')
hot = (SRC / 'partials/hot.html').read_text().rstrip('\n')

SKIP_EL = ('script', 'style', 'option', 'title', 'textarea', 'svg')
HYPH = re.compile(r'(?<![\w@./&#;:-])(\w+(?:-\w+)+)(?![\w./@:-])')
def polish(html):
    """Typographic guard for visible text: no break between a number and its unit, no break at a hyphen."""
    parts = re.split(r'(<[^>]+>)', html)
    skip = None; prev_tag = ''
    for i, part in enumerate(parts):
        if part.startswith('<'):
            m = re.match(r'<(/?)([a-zA-Z0-9]+)', part)
            if m:
                closing, tag = m.group(1) == '/', m.group(2).lower()
                if skip and closing and tag == skip: skip = None
                elif not skip and not closing and tag in SKIP_EL and not part.endswith('/>'): skip = tag
            prev_tag = part
            continue
        if skip or not part.strip():
            continue
        t = re.sub(r"(?<=[A-Za-z0-9])'(?=[A-Za-z])", '\u2019', part)  # apostrophes inside words: Kazakhstan's, don't
        t = re.sub(r"(?<=s)'(?=[\s.,;:)]|$)", '\u2019', t)  # plural possessives: sponsors'
        t = re.sub(r'(\d) mo\b', r'\1&nbsp;mo', t)
        t = re.sub(r'(\d) (million|months|days|weeks|years)\b', r'\1&nbsp;\2', t)
        if not prev_tag.startswith('<span class="nw"'):
            t = HYPH.sub(r'<span class="nw">\1</span>', t)
        parts[i] = t
    return ''.join(parts)

def out_path(slug):
    return 'index.html' if slug == '' else ('404.html' if slug == '404' else f'{slug}/index.html')

def links(html, slug, mode):
    depth = 0 if slug in ('', '404') else slug.count('/') + 1
    pre = '../' * depth
    def L(m):
        target, _, h = m.group(1).partition('#')
        h = '#' + h if h else ''
        if mode == 'preview':
            return pre + ('index.html' if target == '' else f'{target}/index.html') + h
        return ('/' if target == '' else f'/{target}/') + h
    def A(m):
        return (pre if mode == 'preview' else '/') + 'assets/' + m.group(1)
    html = re.sub(r'\{\{L:([^}]*)\}\}', L, html)
    html = re.sub(r'\{\{A:([^}]*)\}\}', A, html)
    return html

def mark_current(header, slug):
    """aria-current on the menu links (desktop and phone menus) for the page or section shown."""
    def r(m):
        target = m.group(1)
        if target == slug and slug:
            return m.group(0) + ' aria-current="page"'
        if target == 'insights' and slug.startswith('insights/'):
            return m.group(0) + ' aria-current="true"'
        return m.group(0)
    return re.sub(r'<nav\b.*?</nav>', lambda n: re.sub(r'href="\{\{L:([^}#]*)\}\}"', r, n.group(0)), header, flags=re.S)

def page(name, info, mode):
    slug = info['slug']
    head = (SRC / f'pages/{name}.head.html').read_text()[:-1]
    main = (SRC / f'pages/{name}.html').read_text()[:-1]  # the file ends with one added newline
    head, main = registry.fill(head, REG), registry.fill(main, REG)
    if mode == 'preview':
        head = head.replace('</title>\n', f'</title>\n<meta name="claude:search" content="{PREVIEW_NOTE}">\n', 1)
    else:
        if USE_ANALYTICS: head = head + '\n' + ANALYTICS
        if name == 'home' and SITE_VERIFICATION:
            head = head.replace('</title>\n', '</title>\n' + '\n'.join(SITE_VERIFICATION) + '\n', 1)
            assert 'google-site-verification' in head and 'msvalidate.01' in head
    header = header_t.replace('{{HDRCLASS}}', ' over' if info.get('over') else '')
    if slug == 'contact':  # the buttons would link to the page itself: mark them, and CSS hides them (the header one keeps its width so the nav does not shift)
        header = header.replace('<a class="btn btn-sm hdr-cta" href="{{L:contact}}">', '<a class="btn btn-sm hdr-cta" href="{{L:contact}}" aria-current="page">', 1)
        header = header.replace('<a class="btn btn-block" href="{{L:contact}}">', '<a class="btn btn-block" href="{{L:contact}}" aria-current="page">', 1)
        assert header.count('aria-current="page"') == 2
    header = mark_current(header, slug)
    footer = footer_t.replace('{{YEAR}}', BUILD_DATE[:4])
    tail = '\n\n<script src="{{A:js/site.js}}" defer></script>\n'
    if mode == 'preview' and info.get('hot'):
        tail += hot + '\n'
    body = polish(header + '\n\n<main id="main">\n' + main + '\n</main>\n' + footer)
    html = ('<!DOCTYPE html>\n<html lang="en">\n<head>\n' + head + '\n</head>\n<body>\n'
            '<a class="skip" href="#main">Skip to content</a>\n' + body + tail + '</body>\n</html>\n')
    html = links(html, slug, mode)
    left = re.findall(r'\{\{[^}]*\}\}', html)
    assert not left, (name, left[:5])
    return html

def build(mode):
    out = WORK / ('preview' if mode == 'preview' else 'site')
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(SRC / 'static', out)
    for name, info in pages.items():
        p = out / out_path(info['slug'])
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(page(name, info, mode))
    checked = json.loads((SRC / 'data/registry.json').read_text())['checked']
    urls = [(i['slug'], i.get('modified') or (max(SITE_DATE, checked) if n in REG_PAGES else SITE_DATE))
            for n, i in pages.items() if i['slug'] != '404']
    (out / 'sitemap.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        ''.join(f'  <url><loc>{DOMAIN}/{s + "/" if s else ""}</loc><lastmod>{d}</lastmod></url>\n' for s, d in urls) +
        '</urlset>\n')
    if mode == 'preview':  # the page was renamed after the preview link was shared
        (out / 'early-phase').mkdir(exist_ok=True)
        (out / 'early-phase/index.html').write_text(
            '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>First-in-Human | Vantage Clinical Solutions</title>'
            '<meta name="robots" content="noindex"><meta http-equiv="refresh" content="0; url=../first-in-human/index.html"></head>'
            '<body><p>This page is now <a href="../first-in-human/index.html">First-in-Human</a>.</p></body></html>\n')
    if mode == 'prod':
        (out / 'CNAME').write_text('vantage-ct.com\n')
        (out / '.nojekyll').write_text('')
        for old, new in REDIRECTS.items():
            target, _, h = new.partition('#')
            url = f'/{target}/' + (f'#{h}' if h else '')
            (out / old).write_text(
                '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>The Vantage Brief | Vantage Clinical Solutions</title>'
                f'<meta name="robots" content="noindex"><link rel="canonical" href="{DOMAIN}{url}"><meta http-equiv="refresh" content="0; url={url}"></head>'
                f'<body><p>The Vantage Brief now comes by email. Sign up on our <a href="{url}">Insights page</a> for the next issue.</p></body></html>\n')
    print(f'{mode}: {len(pages)} pages -> {out}')

if __name__ == '__main__':
    for mode in (sys.argv[1:] or ['preview', 'prod']):
        assert mode in ('preview', 'prod'), mode
        build(mode)
