import re, html, sys
from pathlib import Path
def text(p):
    s=Path(p).read_text()
    m=re.search(r'<main id="main">(.*)</main>',s,re.S).group(1)
    m=re.sub(r'<(script|style|svg)[^>]*>.*?</\1>','',m,flags=re.S)
    m=re.sub(r'<(h1|h2|h3)[^>]*>','\n## ',m); m=re.sub(r'</(h1|h2|h3)>','\n',m)
    m=re.sub(r'<p class="eyebrow"[^>]*>','\n[eyebrow] ',m)
    m=re.sub(r'<(li|dt)[^>]*>','\n- ',m)
    m=re.sub(r'<(p|div|section|figcaption|tr|summary)[^>]*>','\n',m)
    m=re.sub(r'<[^>]+>','',m); m=html.unescape(m).replace('\xa0',' ')
    m=re.sub(r'[ \t]+',' ',m); m=re.sub(r'\n\s*\n+','\n',m)
    return m.strip()
for n in sys.argv[1:]:
    print('=========',n); print(text('preview/'+n))
