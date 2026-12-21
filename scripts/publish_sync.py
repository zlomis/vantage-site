"""Copy a fresh build over a checkout of the live branch: python3 scripts/publish_sync.py site/ path/to/main-checkout/
Files on the live branch that the build does not produce are removed, except the ones in KEEP."""
import filecmp, shutil, sys
from pathlib import Path

KEEP = {'.git', '.github', 'CNAME', 'email', 'vantage-logo-white.png'}  # email/ and the white logo serve the team's email signatures
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
assert (src / 'index.html').exists() and (dst / '.git').exists(), 'usage: publish_sync.py BUILD_DIR LIVE_CHECKOUT'
changed = []
for p in sorted(src.rglob('*')):
    if p.is_file():
        q = dst / p.relative_to(src)
        if not q.exists() or not filecmp.cmp(p, q, shallow=False):
            q.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, q)
            changed.append(str(p.relative_to(src)))
for q in sorted(dst.rglob('*'), reverse=True):
    rel = q.relative_to(dst)
    if rel.parts[0] in KEEP: continue
    if q.is_file() and not (src / rel).exists():
        q.unlink(); changed.append(f'removed {rel}')
    elif q.is_dir() and not any(q.iterdir()):
        q.rmdir()
print(f'{len(changed)} file(s) changed' + (': ' + ', '.join(changed[:30]) if changed else ''))
