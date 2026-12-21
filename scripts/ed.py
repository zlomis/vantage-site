"""Exact-match editing helper: rep(path, [(old, new), ...]) or rep(path, [(old, new, count), ...])."""
import sys
def rep(p, pairs):
    s = open(p).read()
    for item in pairs:
        old, new = item[0], item[1]
        want = item[2] if len(item) > 2 else 1
        n = s.count(old)
        if n != want:
            raise SystemExit(f'{p}: expected {want} of {old[:120]!r}, found {n}')
        s = s.replace(old, new)
    open(p, 'w').write(s)
