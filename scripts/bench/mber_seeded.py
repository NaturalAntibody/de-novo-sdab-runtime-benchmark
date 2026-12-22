"""Run mber-vhh with a fixed run-level seed (mBER itself has no seed option; docs/protocol.md §3).

Seeds numpy (per-trajectory seeds come from np.random.randint), torch (ESM2 sampling) and python `random`
once at start-up, then calls the unmodified mBER CLI. PYTHONHASHSEED must be set in the environment
*before* Python starts (final_seqs = list(set(...)) ordering); scripts/run/mber.sh does that.

Usage: python scripts/bench/mber_seeded.py --seed 1001 --settings configs/mber_pdl1.yml
"""
import os
import random
import sys

import numpy as np
import torch


def main() -> None:
    argv = sys.argv[1:]
    if "--seed" not in argv:
        sys.exit("usage: mber_seeded.py --seed N <mber-vhh args>")
    i = argv.index("--seed")
    seed = int(argv[i + 1])
    del argv[i:i + 2]
    if os.environ.get("PYTHONHASHSEED") is None:
        print("[mber_seeded] WARNING: PYTHONHASHSEED not set; final_seqs order will not be reproducible", flush=True)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    print(f"[mber_seeded] run seed={seed} PYTHONHASHSEED={os.environ.get('PYTHONHASHSEED')}", flush=True)
    from mber_protocols.stable.VHH_binder_design import cli
    sys.argv = ["mber-vhh"] + argv
    cli.main()


if __name__ == "__main__":
    main()
