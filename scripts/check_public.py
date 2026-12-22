"""Check the files git would publish (tracked + untracked-but-not-ignored) for site and personal details.

Scans text files and the text inside .gz files for absolute home paths, e-mail addresses and any extra patterns
listed one regex per line in internal/private_patterns.txt (git-ignored: names, host names, user names); a line
`<regex> !! <path>,<path>` exempts those files (e.g. author names in CITATION.cff). Also
enforces size limits (50 MB per file, 500 MB in total). Embedded notebook images are skipped.

Usage: python3 scripts/check_public.py        exit code 0 = clean, 1 = findings
"""
import gzip
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_EXT = {".md", ".txt", ".tsv", ".csv", ".yml", ".yaml", ".sh", ".py", ".env", ".diff", ".lock",
            ".ipynb", ".log", ".time", ".cff", ".json", ".pdb", ".cif", ""}
PATTERNS = [r"/home/[A-Za-z0-9._-]", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(com|org|net|pl|eu|io|edu)\b"]
ALLOW = [re.compile(p) for p in [r"noreply@", r"@users\.noreply", r"/home/conda/feedstock_root"]]


def published_files():
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, check=True, capture_output=True).stdout.decode()
    return [ROOT / f for f in out.split("\0") if f and (ROOT / f).is_file()]


def main():
    extra = ROOT / "internal" / "private_patterns.txt"
    lines = ([l.strip() for l in extra.read_text().splitlines() if l.strip() and not l.startswith("#")]
             if extra.exists() else [])
    if not extra.exists():
        print(f"note: {extra.relative_to(ROOT)} not found; checking generic patterns only")
    rxs = [(re.compile(p, re.I), set()) for p in PATTERNS]
    for l in lines:
        pat, _, exempt = l.partition(" !! ")
        rxs.append((re.compile(pat.strip(), re.I), {e.strip() for e in exempt.split(",") if e.strip()}))
    files = published_files()
    bad = []
    for p in files:
        rel = p.relative_to(ROOT)
        if p.suffix == ".gz":
            with gzip.open(p, "rt", errors="replace") as f:
                s = f.read()
        elif p.suffix in TEXT_EXT:
            s = p.read_text(errors="replace")
            if p.suffix == ".ipynb":
                s = re.sub(r'"image/[a-z+]+": "[^"]*"', '"image": "<stripped>"', s)
        else:
            continue
        for rx, exempt in rxs:
            if str(rel) in exempt:
                continue
            for m in rx.finditer(s):
                ctx = s[max(0, m.start() - 40): m.end() + 40]
                if any(a.search(ctx) for a in ALLOW):
                    continue
                bad.append(f"{rel}: {rx.pattern!r}: ...{ctx.strip()!r}...")
                break
    sizes = sorted(((p.stat().st_size, p) for p in files), reverse=True)
    total = sum(s for s, _ in sizes)
    print(f"published files: {len(files)}, {total / 1e6:.1f} MB; largest {sizes[0][0] / 1e6:.1f} MB "
          f"({sizes[0][1].relative_to(ROOT)})")
    bad += [f"file over 50 MB: {p.relative_to(ROOT)}" for s, p in sizes if s > 50e6]
    if total > 500e6:
        bad.append(f"published total over 500 MB: {total / 1e6:.0f} MB")
    for b in bad[:50]:
        print("FOUND:", b)
    print("check_public:", "FAILED" if bad else "passed", f"({len(bad)} findings)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
