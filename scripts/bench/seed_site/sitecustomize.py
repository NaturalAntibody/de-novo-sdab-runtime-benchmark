"""Seed every Python process of a run at interpreter start-up (no tool code changes).

Active only when BENCH_SEED is set and this directory is on PYTHONPATH. Used for BoltzGen, whose design /
inverse-folding / folding steps run as separate subprocesses with no seed option (only filtering has random_state=0).
Seeds python `random`, numpy and torch (torch only if importable in that interpreter). GPU kernels can still be
non-deterministic, so replicate seeds give distinct, recorded, not bitwise-reproducible runs.
"""
import os

_seed = os.environ.get("BENCH_SEED")
if _seed is not None:
    _s = int(_seed)
    import random
    random.seed(_s)
    try:
        import numpy as _np
        _np.random.seed(_s)
    except Exception:
        pass
    try:
        import torch as _torch
        _torch.manual_seed(_s)
    except Exception:
        pass
