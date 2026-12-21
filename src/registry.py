"""ClinicalTrials.gov figures for the site, rendered from data/registry.json (rewritten monthly by
scripts/registry_refresh.py) and data/curation.json (kept by hand). Pages use {{REG:name}} placeholders."""
import datetime, html, json, re
from collections import Counter
from pathlib import Path

OPEN = ['NOT_YET_RECRUITING', 'RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION']
# Status shown for a study's sites in Kazakhstan: the first of these found among them, else the overall status
SHOW_ORDER = ['RECRUITING', 'ENROLLING_BY_INVITATION', 'NOT_YET_RECRUITING', 'ACTIVE_NOT_RECRUITING']
GROUPS = {  # status: (filter key, tag color, label), in the order the list and pills use
    'RECRUITING': ('rec', 'g', 'Recruiting'),
    'ENROLLING_BY_INVITATION': ('inv', 'g', 'Enrolling by Invitation'),
    'ACTIVE_NOT_RECRUITING': ('act', 'b', 'Active, Not Recruiting'),
    'NOT_YET_RECRUITING': ('soon', 'a', 'Not Yet Recruiting'),
}
WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def num(n):
    return WORDS[n] if 0 <= n < 10 else str(n)


def esc(s):
    return html.escape(s, quote=False)


def attr(s):
    return html.escape(s, quote=True).replace('&#x27;', "'")


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f'{d:%B} {d.day}, {d.year}'


def pct(n, top):
    return f'{round(n / top * 100, 1):g}'


def and_list(items, serial=False):
    items = list(items)
    if len(items) < 2: return ''.join(items)
    return ', '.join(items[:-1]) + (', and ' if serial else ' and ') + items[-1]


class Cities:
    def __init__(self, cur):
        self.table = cur['cities']
        self.alias = {}
        for c in self.table:
            for a in [c['name']] + c['aliases']:
                self.alias[a.lower()] = c['name']
        self.ignore = {x.lower() for x in cur['ignore_cities']}

    def norm(self, raw):
        k = ' '.join(raw.split())
        if not k or k.lower() in self.ignore: return None
        return self.alias.get(k.lower(), k)


def shown_status(s):
    return next((st for st in SHOW_ORDER if st in s['kz_status']), s['overall'])


def phase_label(s):
    if s['type'] == 'OBSERVATIONAL': return 'Observational'
    if s['type'] == 'EXPANDED_ACCESS': return 'Expanded access'
    ph = [p for p in s['phases'] if p != 'NA']
    if not ph: return 'Interventional'
    if 'EARLY_PHASE1' in ph: return 'Early Phase&nbsp;1'
    return 'Phase&nbsp;' + '/'.join(sorted({p.replace('PHASE', '') for p in ph}))


def auto_title(s):
    """Title for an open study nobody has named yet: the registry acronym, a leading study name, or the brief title."""
    ac = re.sub(r'[\u2122\u00ae\u00a9]', '', s.get('acronym') or '').strip()
    if ac and len(ac) <= 40 and len(re.findall(r'\d', ac)) < 4:  # skip sponsor codes such as D1843R00359
        return esc(ac)
    t = ' '.join(re.sub(r'[\u2122\u00ae\u00a9]', '', s.get('title') or '').split())
    m = re.match(r'(?:The )?([A-Z][A-Z0-9]{2,}(?:-[A-Z0-9]+)*)(?: Study)?\s*(?::|\s-\s)', t)
    if m: return esc(m.group(1))
    if len(t) > 70: t = t[:70].rsplit(' ', 1)[0].rstrip(',;:-') + '\u2026'
    return esc(t) or s['nct']


def auto_ind(s):
    conds = [c.strip().rstrip('.') for c in s.get('conditions') or [] if c.strip()]
    if not conds: return ''
    t = conds[0]
    if len(conds) > 1 and len(t) + len(conds[1]) < 78: t += ', ' + conds[1]
    if len(t) > 90: t = t[:90].rsplit(' ', 1)[0].rstrip(',;:-') + '\u2026'
    return esc(t)


def area_of(s, cur, curated):
    if s['nct'] in curated: return curated[s['nct']]
    text = ' '.join([s.get('title') or ''] + list(s.get('conditions') or []))
    for area, pat in cur['area_rules']:
        if re.search(pat, text, re.I): return area
    return 'Other'


def bars(rows):
    """rows: [(label html, count)] already in order."""
    top = max(n for _, n in rows)
    return '\n'.join(f'<div class="sb" role="listitem"><span>{label}</span><i style="width:{pct(n, top)}%"></i>'
                     f'<b>{n}<span class="sr"> {"study" if n == 1 else "studies"}</span></b></div>' for label, n in rows)


def values(data_dir):
    data_dir = Path(data_dir)
    reg = json.loads((data_dir / 'registry.json').read_text())
    cur = json.loads((data_dir / 'curation.json').read_text())
    cities = Cities(cur)
    studies = reg['studies']
    co_rank = {c['name']: i for i, c in enumerate(cur['companies'])}
    curated_area = {n: a for a, ns in cur['areas'].items() for n in ns}
    area_rank = {a: i for i, a in enumerate(cur['areas'])}
    v = {}

    # All sponsors
    a = reg['all']
    v['total'], v['interventional'], v['open'] = str(a['total']), str(a['interventional']), str(a['open'])
    v['total_floor'] = str((a['total'] - 1) // 10 * 10)  # "More than 290" stays true at 295 and at 300
    v['date'] = long_date(reg['checked'])
    v['month'] = f'{datetime.date.fromisoformat(reg["checked"]):%B %Y}'
    v['first_searched'] = long_date(cur['first_searched'])

    # The major companies' studies
    counts = Counter(s['company'] for s in studies)
    by_co = sorted(counts, key=lambda c: (-counts[c], co_rank.get(c, 99)))
    v['majors'], v['companies'] = str(len(studies)), str(len(by_co))
    v['sponsor_bars'] = bars([(esc(c), counts[c]) for c in by_co])

    areas = Counter(area_of(s, cur, curated_area) for s in studies)
    by_area = sorted(areas, key=lambda x: (-areas[x], area_rank.get(x, 99)))
    v['areas_n'] = str(len(by_area))
    v['area_bars'] = bars([(esc(x), areas[x]) for x in by_area])
    groups = []  # areas grouped by count, largest first
    for x in by_area:
        if groups and areas[groups[-1][0]] == areas[x]: groups[-1].append(x)
        else: groups.append([x])
    low = lambda x: x[0].lower() + x[1:]
    def part(g, lead=False):
        names = and_list([low(x) for x in g], serial=True)
        n = areas[g[0]]
        if lead: return f'{names} studies lead with {num(n)}' + (' each' if len(g) > 1 else '')
        return f'{names}, with {num(n)} each' if len(g) > 1 else f'{names} with {num(n)}'
    text = f'Among the {len(studies)} studies from major companies, ' + part(groups[0], lead=True)
    hm = sum(1 for s in studies if s.get('heartmate') and area_of(s, cur, curated_area) == groups[0][0])
    if hm and groups[0] == ['Cardiometabolic and renal']:
        text += f', including {num(hm)} for the HeartMate 3 heart pump'
    if len(groups) > 1: text += ', followed by ' + part(groups[1])
    if len(groups) > 2: text += ', then ' + part(groups[2])
    v['area_text'] = text + '.'

    # Cities: every regional center named in the studies goes on the map; smaller towns are counted, not mapped
    places = set()
    for s in studies:
        places.update(c for c in map(cities.norm, s['cities']) if c)
    shown = [c for c in cities.table if c['name'] in places]
    dots = []
    for i, c in enumerate(shown):
        cls = 'dot' + (f' {c["dot"]}' if c['dot'] else '')
        pos = f'left:{c["left"]}%;top:{c["top"]}%'
        if c['label'] is None:
            dots.append(f'<span class="{cls}" style="{pos};--d:{i}" aria-hidden="true" title="{attr(c["name"])}"></span>')
        else:
            lab = 'city' + (f' {c["label"]}' if c['label'] else '')
            dots.append(f'<span class="{cls}" style="{pos};--d:{i}" aria-hidden="true"></span>'
                        f'<span class="{lab}" style="{pos}" aria-hidden="true">{esc(c["name"])}</span>')
    v['map_dots'] = '\n'.join(dots)
    v['map_list'] = ', '.join(esc(c['name']) for c in shown)
    v['cities_n'] = str(len(shown))
    v['cities_plus'] = f'{len(shown)}+' if len(places) > len(shown) else str(len(shown))

    # Open or active studies (overall status), shown with the status of their sites in Kazakhstan
    order = {n: i for i, n in enumerate(cur['open_order'])}
    gkeys = list(GROUPS)
    opened = [s for s in studies if s['overall'] in OPEN]
    opened.sort(key=lambda s: (gkeys.index(shown_status(s)), order.get(s['nct'], len(order)),
                               '' if s['nct'] in order else ''.join(chr(255 - ord(ch)) for ch in s['nct'])))
    rows, used_cos, used_cities, per_group = [], set(), set(), Counter()
    for s in opened:
        key, color, label = GROUPS[shown_status(s)]
        per_group[key] += 1
        title, ind = cur['titles'].get(s['nct']) or (auto_title(s), auto_ind(s))
        cs = sorted({c for c in map(cities.norm, s['cities']) if c})
        used_cos.add(s['company']); used_cities.update(cs)
        rows.append(f'<li class="srow" data-status="{key}" data-sponsor="{attr(s["company"])}" data-city="{attr("|".join(cs))}">'
                    f'<div><h3>{title}</h3><span class="co">{esc(s["company"])}</span></div>'
                    f'<div><p class="ind">{ind}</p><span class="ph2">{phase_label(s)}</span></div>'
                    f'<div class="ci"><b>Sites</b>{esc(", ".join(cs))}</div>'
                    f'<div class="st"><span class="tag {color}">{label}</span>'
                    f'<a href="https://clinicaltrials.gov/study/{s["nct"]}" target="_blank" rel="noopener">{s["nct"]}'
                    f'<span class="sr"> on ClinicalTrials.gov</span></a></div></li>')
    n = len(opened)
    v['majors_open'] = str(n)
    v['open_h2'] = f'{n} Open or Active {"Study" if n == 1 else "Studies"} From These Companies'
    v['showing'] = f'Showing {n} {"study" if n == 1 else "studies"}'
    v['open_rows'] = '\n'.join(rows)
    pills = [f'<button type="button" class="pill" data-pick="all" aria-pressed="true">All <span data-n>{n}</span></button>']
    for st in gkeys:
        key, _, label = GROUPS[st]
        if per_group[key]:
            pills.append(f'<button type="button" class="pill" data-pick="{key}" aria-pressed="false">{label} <span data-n>{per_group[key]}</span></button>')
    v['open_pills'] = '\n'.join(pills)
    v['open_sponsor_opts'] = ''.join(f'<option>{esc(c)}</option>' for c in sorted(used_cos, key=str.lower))
    v['open_city_opts'] = ''.join(f'<option>{esc(c)}</option>' for c in sorted(used_cities, key=str.lower))

    # Home: the companies with open Phase 3 trials
    p3 = [s for s in opened if 'PHASE3' in s['phases']]
    p3c = Counter(s['company'] for s in p3)
    names = sorted(p3c, key=lambda c: (-p3c[c], by_co.index(c)))
    v['home_p3'] = (f', among them {"Phase&nbsp;3 trials" if len(p3) > 1 else "a Phase&nbsp;3 trial"} from {esc(and_list(names))}'
                    if names else '')
    return v


def fill(text, vals):
    def r(m):
        if m.group(1) not in vals: raise KeyError(f'unknown placeholder {{{{REG:{m.group(1)}}}}}')
        return vals[m.group(1)]
    return re.sub(r'\{\{REG:([a-z0-9_]+)\}\}', r, text)
