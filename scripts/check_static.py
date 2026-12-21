"""Static checks on the builds: links and anchors, plus the house copy rules on visible text.
python3 scripts/check_static.py               both builds that exist (preview/ and site/)
python3 scripts/check_static.py site          site/ only (the monthly refresh runs this)
Names that must stay off the site are not kept in this public repository: set VANTAGE_PRIVATE_TERMS to a regular
expression of them (the list is in the team's private project notes) to check for them too."""
import os, re, sys, html
from pathlib import Path
from html.parser import HTMLParser

WORK = Path(__file__).resolve().parent.parent
BUILDS = {n: WORK / n for n in (sys.argv[1:] or ['preview', 'site']) if (WORK / n).is_dir()}
assert BUILDS, 'no build to check: run python3 src/build.py first'
problems = []

class Collect(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.refs, self.text, self.headings = set(), [], [], []
        self.skip = 0; self.hstack = None; self.in_body = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a: self.ids.add(a['id'])
        if tag == 'a' and a.get('name'): self.ids.add(a['name'])
        for k in ('href', 'src'):
            if a.get(k): self.refs.append((tag, k, a[k]))
        if a.get('srcset'):
            for part in a['srcset'].split(','):
                self.refs.append((tag, 'srcset', part.strip().split(' ')[0]))
        if tag == 'body': self.in_body = True
        if tag in ('script', 'style', 'svg', 'noscript', 'template'): self.skip += 1
        if tag in ('h1', 'h2', 'h3'): self.hstack = [tag, '']
    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'svg', 'noscript', 'template'): self.skip -= 1
        if tag in ('h1', 'h2', 'h3') and self.hstack:
            self.headings.append((self.hstack[0], ' '.join(self.hstack[1].split()))); self.hstack = None
    def handle_data(self, data):
        if self.skip or not self.in_body: return
        self.text.append(data)
        if self.hstack: self.hstack[1] += data

def parse(p):
    c = Collect(); c.feed(p.read_text()); return c

# ---- links and anchors
for bname, root in BUILDS.items():
    pages = {p: parse(p) for p in root.rglob('*.html')}
    for p, c in pages.items():
        for tag, k, ref in c.refs:
            if re.match(r'^(https?:|mailto:|tel:|data:|javascript:)', ref): continue
            path, _, frag = ref.partition('#')
            if bname == 'site':
                if path.startswith('/'): tgt = root / path.lstrip('/')
                elif path == '': tgt = p
                else: tgt = (p.parent / path)
            else:
                if path.startswith('/'):
                    problems.append(f'{bname}: root link in preview {p.relative_to(root)} -> {ref}'); continue
                tgt = p if path == '' else (p.parent / path)
            tgt = tgt.resolve()
            if tgt.is_dir(): tgt = tgt / 'index.html'
            if not tgt.exists():
                problems.append(f'{bname}: broken {k} in {p.relative_to(root)} -> {ref}'); continue
            if frag and tgt.suffix == '.html':
                tc = pages.get(tgt) or parse(tgt)
                if frag not in tc.ids:
                    problems.append(f'{bname}: missing anchor #{frag} in {tgt.relative_to(root)} (from {p.relative_to(root)})')

# ---- copy rules on the preview build's visible text
MINOR = {'a','an','the','and','but','or','nor','for','so','yet','as','at','by','in','of','on','to','up','via','vs','per','is','it'}
BRIT = r'\b(organis\w*|programme\w*|colour\w*|centre\w*|licence\b|analys(e|ing)\b|favour\w*|behaviour\w*|honour\w*|labour\w*|travell\w*|modell\w*|cancell\w*|catalogue\w*|defence\b|judgement\b|enrol\b|enrolment\w*|recognis\w*|prioritis\w*|optimis\w*|utilis\w*|harmonis\w*|authoris\w*|characteris\w*|minimis\w*|emphasis(e|ing)\b|whilst|amongst|paediatric\w*|haemato\w*|oestro\w*|anaesth\w*|foetal|tumour\w*)'
BANNED = [
    (r'[\u2013\u2014]', 'en or em dash'),
    (r'\bUSD\b', '"USD" (use $)'),
    (r'\bEarly[ -]Phase\b(?! studies run abroad)', '"Early Phase" label'),
    (r'Kazakh counsel', 'counsel claim'),
    (r'[Dd]raft for legal review', 'draft note'),
    (r'as of 2024', 'stale date'),
    (r'works across Kazakhstan\'s life sciences sector', 'old Beyond trials line'),
    (r'See the sources', 'see-the-sources line'),
    (r'@(?!vantage-ct\.com)[\w-]+\.\w+', 'email other than info@'),
    (r'\b(?!info@)\w+@vantage-ct\.com', 'email other than info@'),
]
if os.environ.get('VANTAGE_PRIVATE_TERMS'):
    BANNED.append((os.environ['VANTAGE_PRIVATE_TERMS'], 'name kept off the site'))
else:
    print('Note: VANTAGE_PRIVATE_TERMS is not set, so names kept off the site were not checked.')
ALLOWED_NOT_CLIENTS = {'terms/index.html', 'sources/index.html', 'insights/fda-data-from-kazakhstan/index.html'}
root = BUILDS.get('preview') or BUILDS['site']
for p in sorted(root.rglob('*.html')):
    rel = str(p.relative_to(root))
    c = parse(p)
    text = html.unescape(' '.join(c.text)).replace('\xa0', ' ')
    text = ' '.join(text.split())
    for pat, label in BANNED:
        for m in re.finditer(pat, text):
            problems.append(f'copy: {label} in {rel}: ...{text[max(0, m.start()-50):m.end()+50]}...')
    if 'not Vantage clients' in text and rel not in ALLOWED_NOT_CLIENTS:
        problems.append(f'copy: client disclaimer in {rel}')
    for m in re.finditer(BRIT, text, flags=re.I):
        if text[:m.start()].endswith('International Financial '): continue  # Astana International Financial Centre
        problems.append(f'copy: British spelling "{m.group(0)}" in {rel}')
    for m in re.finditer(r'(?<![\d/])(:)\s+([a-z])', text):
        ctx = text[max(0, m.start()-40):m.end()+30]
        if re.search(r'https?$|\d$', text[max(0, m.start()-8):m.start()]): continue
        problems.append(f'copy: lowercase after colon in {rel}: ...{ctx}...')
    for tag, h in c.headings:
        h2 = re.sub(r'\([a-z][a-z ]*\)', '', h)  # generic drug names stay lowercase
        words = [w for w in re.findall(r"[A-Za-z][\w'\u2019]*(?:-[\w'\u2019]+)*", h2) if w not in ('mBC', 'iCaReMe')]
        for i, w in enumerate(words):
            first = w.split('-')[0]
            if i and first.lower() in MINOR: continue
            if first[0].islower() and first not in ('vs', 'e'):
                problems.append(f'copy: heading not in Title Case in {rel}: <{tag}> {h}')
                break

# ---- page titles and meta descriptions, which polish() does not touch
for p in sorted(root.rglob('*.html')):
    rel = str(p.relative_to(root))
    raw = p.read_text()
    metas = re.findall(r'<meta (?:name|property)="(?:description|og:description|og:title|twitter:description)" content="([^"]*)"', raw)
    metas += re.findall(r'<title>([^<]*)</title>', raw)
    for t in metas:
        t = html.unescape(t)
        for pat, label in BANNED:
            if re.search(pat, t): problems.append(f'meta: {label} in {rel}: {t}')
        for m in re.finditer(r'(?<![\d/])(:)\s+([a-z])', t):
            problems.append(f'meta: lowercase after colon in {rel}: {t}')
        if re.search(BRIT, t, flags=re.I): problems.append(f'meta: British spelling in {rel}: {t}')
    # JSON-LD text too
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, flags=re.S):
        for pat, label in BANNED:
            if re.search(pat, block): problems.append(f'json-ld: {label} in {rel}')
        for m in re.finditer(r'(?<![\d/])(:)\s+([a-z])', block):
            ctx = block[max(0, m.start()-40):m.end()+20]
            if '"' in block[m.start()-3:m.start()]: continue
            problems.append(f'json-ld: lowercase after colon in {rel}: ...{ctx}...')

css = (root / 'assets/css/site.css').read_text()
if 'letter-spacing' in css: problems.append('css: letter-spacing present')

print('\n'.join(problems) if problems else 'No problems found.')
print(f'{len(problems)} problem(s)')
sys.exit(1 if problems else 0)
