#!/usr/bin/env python3
"""Refresh src/data/registry.json from the ClinicalTrials.gov API (v2). Run monthly by the
"Refresh ClinicalTrials.gov figures" workflow on the main branch; safe to run by hand.

  python3 scripts/registry_refresh.py                  fetch, check, write
  python3 scripts/registry_refresh.py --dry-run        fetch and check, print the result, write nothing
  python3 scripts/registry_refresh.py --raw file.json  use a saved API response instead of fetching (for tests)

Method (matches the site's Sources page): Studies whose locations include Kazakhstan. Open means the overall
status is recruiting, not yet recruiting, active or enrolling by invitation. The major companies' studies are those
that list one of the companies in src/data/curation.json (or its units) as lead sponsor or, failing that, as a
collaborator, each counted once, under the first company that matches.

Exit codes: 0 written (or dry run passed); 2 the new figures failed a sanity check, nothing written; 1 error."""
import argparse, datetime, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
API = 'https://clinicaltrials.gov/api/v2/studies'
TERM = 'AREA[LocationCountry]Kazakhstan'
OPEN = ['NOT_YET_RECRUITING', 'RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION']
FIELDS = ('NCTId,BriefTitle,Acronym,OverallStatus,LeadSponsorName,CollaboratorName,StudyType,Phase,Condition,'
          'LocationCountry,LocationCity,LocationStatus,InterventionName')
UA = 'VantageClinicalSite/1.0 (+https://vantage-ct.com; monthly registry refresh)'
IN_ACTIONS = os.environ.get('GITHUB_ACTIONS') == 'true'


def note(level, msg):
    print(f'::{level}::{msg}' if IN_ACTIONS else f'{level.upper()}: {msg}', flush=True)


def get(params):
    url = API + '?' + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception as e:  # network hiccups and rate limits: wait and retry
            if attempt == 4: raise RuntimeError(f'ClinicalTrials.gov request failed: {e}') from e
            time.sleep(10 * (attempt + 1))


def count(term, **extra):
    return get({'query.term': term, 'countTotal': 'true', 'pageSize': 1, 'fields': 'NCTId', **extra})['totalCount']


def fetch():
    studies, token, total = [], None, None
    for _ in range(20):
        params = {'query.term': TERM, 'pageSize': 1000, 'countTotal': 'true', 'fields': FIELDS}
        if token: params['pageToken'] = token
        j = get(params)
        if total is None: total = j.get('totalCount')
        studies += j.get('studies', [])
        token = j.get('nextPageToken')
        if not token: break
    return {'totalCount': total, 'studies': studies,
            'count_open': count(TERM, **{'filter.overallStatus': ','.join(OPEN)}),
            'count_interventional': count(f'{TERM} AND AREA[StudyType]INTERVENTIONAL')}


def process(raw, companies):
    pats = [(c['name'], re.compile(c['match'])) for c in companies]
    out = []
    for s in raw:
        p = s.get('protocolSection', {})
        sc = p.get('sponsorCollaboratorsModule', {})
        lead = (sc.get('leadSponsor') or {}).get('name', '')
        coll = [c.get('name', '') for c in sc.get('collaborators', [])]
        co = (next((n for n, rx in pats if rx.search(lead)), None)
              or next((n for n, rx in pats if any(rx.search(c) for c in coll)), None))
        if not co: continue
        idm = p.get('identificationModule', {})
        locs = [l for l in p.get('contactsLocationsModule', {}).get('locations', []) if l.get('country') == 'Kazakhstan']
        ivs = [i.get('name', '') for i in p.get('armsInterventionsModule', {}).get('interventions', [])]
        title = idm.get('briefTitle', '')
        out.append({
            'nct': idm.get('nctId', ''), 'company': co,
            'overall': p.get('statusModule', {}).get('overallStatus', ''),
            'kz_status': sorted({l['status'] for l in locs if l.get('status')}),
            'phases': p.get('designModule', {}).get('phases', []),
            'type': p.get('designModule', {}).get('studyType', ''),
            'acronym': idm.get('acronym', ''), 'title': title,
            'conditions': p.get('conditionsModule', {}).get('conditions', []),
            'cities': sorted({l['city'] for l in locs if l.get('city')}),
            'heartmate': bool(re.search('heartmate', ' '.join(ivs) + ' ' + title, re.I)),
        })
    return sorted(out, key=lambda s: s['nct'])


def build(fetched, companies, checked):
    raw = fetched['studies']
    n_open = sum(1 for s in raw if s.get('protocolSection', {}).get('statusModule', {}).get('overallStatus') in OPEN)
    n_int = sum(1 for s in raw if s.get('protocolSection', {}).get('designModule', {}).get('studyType') == 'INTERVENTIONAL')
    problems = []
    if fetched.get('totalCount') is not None and fetched['totalCount'] != len(raw):
        problems.append(f'the API reported {fetched["totalCount"]} studies but returned {len(raw)}')
    for label, mine, theirs in (('open', n_open, fetched.get('count_open')), ('interventional', n_int, fetched.get('count_interventional'))):
        if theirs is not None and abs(mine - theirs) > 2:
            problems.append(f'{label}: counted {mine} in the list but the API count is {theirs}')
    reg = {'checked': checked, 'all': {'total': len(raw), 'interventional': n_int, 'open': n_open},
           'studies': process(raw, companies)}
    return reg, problems


def sanity(old, new):
    """Guards against a partial or broken API answer: big jumps stop the update for a person to look at."""
    o, n, errs = old['all'], new['all'], []
    if not 0.8 * o['total'] <= n['total'] <= 1.5 * o['total']:
        errs.append(f'registered studies went from {o["total"]} to {n["total"]}')
    if not 0.8 * o['interventional'] <= n['interventional'] <= n['total']:
        errs.append(f'interventional studies went from {o["interventional"]} to {n["interventional"]}')
    if not 0.5 * o['open'] - 5 <= n['open'] <= 2 * o['open'] + 10:
        errs.append(f'open studies went from {o["open"]} to {n["open"]}')
    om, nm = len(old['studies']), len(new['studies'])
    if not om - 5 <= nm <= om + 20:
        errs.append(f"major companies' studies went from {om} to {nm}")
    gone = sorted({s['nct'] for s in old['studies']} - {s['nct'] for s in new['studies']})
    if len(gone) > 5:
        errs.append(f'{len(gone)} studies dropped out of the list: {", ".join(gone[:10])}')
    for co in {s['company'] for s in old['studies']}:
        a = sum(1 for s in old['studies'] if s['company'] == co); b = sum(1 for s in new['studies'] if s['company'] == co)
        if b < a - 3: errs.append(f'{co} went from {a} to {b} studies')
    return errs


def summary(old, new):
    o, n = old['all'], new['all']
    lines = [f'Registry figures as of {new["checked"]} (previous: {old["checked"]})',
             f'All sponsors: {n["total"]} registered (was {o["total"]}), {n["interventional"]} interventional (was {o["interventional"]}), {n["open"]} open or active (was {o["open"]})',
             f'Major companies: {len(new["studies"])} studies (was {len(old["studies"])}), '
             f'{sum(1 for s in new["studies"] if s["overall"] in OPEN)} open or active (was {sum(1 for s in old["studies"] if s["overall"] in OPEN)})']
    olds, news = {s['nct']: s for s in old['studies']}, {s['nct']: s for s in new['studies']}
    for k in sorted(news.keys() - olds.keys()):
        lines.append(f'New: {k} ({news[k]["company"]}, {news[k]["overall"].lower()}): {news[k]["acronym"] or news[k]["title"][:80]}')
    for k in sorted(olds.keys() - news.keys()):
        lines.append(f'No longer listed: {k} ({olds[k]["company"]})')
    for k in sorted(olds.keys() & news.keys()):
        a, b = olds[k], news[k]
        if (a['overall'], a['kz_status']) != (b['overall'], b['kz_status']):
            lines.append(f'Status: {k} {a["overall"]} {a["kz_status"]} -> {b["overall"]} {b["kz_status"]}')
        if a['cities'] != b['cities']:
            lines.append(f'Cities: {k} {", ".join(a["cities"])} -> {", ".join(b["cities"])}')
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=str(ROOT / 'src/data/registry.json'))
    ap.add_argument('--curation', default=str(ROOT / 'src/data/curation.json'))
    ap.add_argument('--date', help='date of the check, YYYY-MM-DD (default: today in New York)')
    ap.add_argument('--raw', help='saved API response: {"studies": [...]} (skips fetching)')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true', help='write even if a sanity check fails')
    a = ap.parse_args()
    checked = a.date or datetime.datetime.now(ZoneInfo('America/New_York')).date().isoformat()
    companies = json.loads(Path(a.curation).read_text())['companies']
    old = json.loads(Path(a.data).read_text())
    try:
        fetched = json.loads(Path(a.raw).read_text()) if a.raw else fetch()
        new, problems = build(fetched, companies, checked)
    except Exception as e:
        note('error', f'Could not refresh the registry figures: {e}')
        return 1
    errs = problems + sanity(old, new)
    lines = summary(old, new)
    for line in lines: note('notice', line)
    if IN_ACTIONS and os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as f:
            f.write('### ClinicalTrials.gov refresh\n\n' + '\n'.join(f'- {l}' for l in lines + [f'Problem: {e}' for e in errs]) + '\n')
    if errs and not a.force:
        for e in errs: note('error', f'Sanity check: {e}. Nothing was changed.')
        return 2
    if a.dry_run:
        print('Dry run: nothing written.')
        return 0
    Path(a.data).write_text(json.dumps(new, indent=1, ensure_ascii=False) + '\n')
    print(f'Wrote {a.data}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
