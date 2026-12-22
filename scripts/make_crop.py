"""Reproduce mBER's target truncation (VHH protocol defaults) and save the cropped target.

Mirrors TemplateModule._create_truncation in mber-open: ProteinTruncator with pae_matrix=None,
distance_threshold / pae_threshold / gap_penalty from the VHH TemplateConfig defaults.
Then re-crops the cropped file to check that the crop is idempotent.

Run in the `mber` conda env:
    python scripts/make_crop.py
"""

import hashlib
import sys
from pathlib import Path

from mber.core.truncation import ProteinTruncator
from mber_protocols.stable.VHH_binder_design.config import TemplateConfig

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tools/mber-open/protocols/src/mber_protocols/stable/VHH_binder_design/examples/PDL1.pdb"
OUT = ROOT / "inputs/pdl1_cropped.pdb"
HOTSPOTS = "A56"
REGION = "A"


def crop(pdb_text: str) -> str:
    cfg = TemplateConfig()
    t = ProteinTruncator(pdb_content=pdb_text, region_str=REGION, pae_matrix=None,
                         include_surrounding_context=cfg.include_surrounding_context)
    truncated, _full, _chain = t.create_truncation(
        hotspots_str=HOTSPOTS,
        pae_threshold=cfg.pae_threshold,
        distance_threshold=cfg.distance_threshold,
        gap_penalty=cfg.gap_penalty,
    )
    return truncated, cfg


def residues(pdb_text: str):
    seen = []
    for line in pdb_text.splitlines():
        if line.startswith("ATOM") and line[12:16].strip() == "CA":
            seen.append((line[21], int(line[22:26]), line[17:20]))
    return seen


def ranges(nums):
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append(f"{start}-{prev}" if start != prev else f"{start}")
            start = prev = n
    if start is not None:
        out.append(f"{start}-{prev}" if start != prev else f"{start}")
    return ",".join(out)


def main() -> int:
    src = SRC.read_text()
    cropped, cfg = crop(src)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(cropped)

    r0, r1 = residues(src), residues(cropped)
    recropped, _ = crop(cropped)
    r2 = residues(recropped)

    print(f"settings: distance_threshold={cfg.distance_threshold} pae_threshold={cfg.pae_threshold} "
          f"(unused, no PAE) gap_penalty={cfg.gap_penalty} hotspots={HOTSPOTS}")
    print(f"source  : {SRC.name} md5={hashlib.md5(src.encode()).hexdigest()} residues={len(r0)}")
    print(f"cropped : {OUT.relative_to(ROOT)} md5={hashlib.md5(cropped.encode()).hexdigest()} residues={len(r1)}")
    print(f"chains  : {sorted({c for c, _, _ in r1})}")
    print(f"kept    : {ranges([n for _, n, _ in r1])}")
    hs = [x for x in r1 if x[1] == 56]
    print(f"hotspot : {hs}")
    print(f"re-crop identical residue set: {r1 == r2}")
    return 0 if r1 == r2 else 1


if __name__ == "__main__":
    sys.exit(main())
