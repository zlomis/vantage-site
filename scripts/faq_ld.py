"""Rebuild the FAQPage JSON-LD in how-it-works.head.html from the visible FAQ in how-it-works.html."""
import re, json, html
from pathlib import Path
SRC = Path(__file__).resolve().parent.parent / 'src/pages'
body = (SRC / 'how-it-works.html').read_text()
def clean(s):
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s).replace('\xa0', ' ')
    return ' '.join(s.split())
items = []
for m in re.finditer(r'<details class="q"><summary>(.*?)</summary>\s*<div class="a">(.*?)</div></details>', body, re.S):
    items.append({"@type": "Question", "name": clean(m.group(1)), "acceptedAnswer": {"@type": "Answer", "text": clean(m.group(2))}})
assert len(items) == 10, len(items)
ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": items}
head_p = SRC / 'how-it-works.head.html'
head = head_p.read_text()
new = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>'
pat = re.compile(r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "FAQPage".*?</script>', re.S)
assert len(pat.findall(head)) == 1
head = pat.sub(lambda m: new, head)
head_p.write_text(head)
print('FAQ JSON-LD rebuilt with', len(items), 'questions')
