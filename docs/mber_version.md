# Which mBER, and why

**Short version:** we use public upstream commit `031d54f` (2026-01-09), the code of the original manuscript run, with
an **exact environment** (`env/mber_conda_env.yml`, `env/mber_pip_freeze.txt`). Installing mBER by following its
README today gives an environment in which mBER runs out of GPU memory on a 46 GB L40S from the second trajectory on.
The difference is the environment, not the code.

## Facts

- Following the mBER README at HEAD `5cc8e05` (2026-10-21): `environment.yml` asks for `torch>=2.7.1` with the cu128
  index on the wrong line, so pip resolves **torch 2.15.0+cu132**, OpenMM 8.6.1 and transformers 5.27. JAX preallocates
  75% of the GPU, leaving ~11 GB for PyTorch; each trajectory loads a new ESM2 650M and NanoBodyBuilder2 while the
  previous ones stay resident, and trajectory 2 runs out of memory (44.3 of 44.4 GiB).
- Commit `031d54f` is on upstream `main` and public. The code between `031d54f` and `5cc8e05` differs only in the AMBER
  relax tolerance units for OpenMM ≥ 8.4, downloading `stereo_chemical_props.txt` instead of bundling it, and licence
  headers; nothing touches GPU memory or the design algorithm.
- Working environment: Python 3.11, torch 2.12.1+cu130, JAX 0.5.2 / jaxlib 0.5.1, transformers 5.27.1, **OpenMM 8.0.0**,
  pdbfixer 1.9, setuptools 69.5.1, numpy 1.26.4, **matplotlib 3.8.4** (ColabDesign calls `matplotlib.cm.get_cmap`,
  removed in matplotlib 3.9).
- Local changes to `031d54f`: environment pins only (`setuptools<70`, `numpy<2`, `matplotlib==3.8.4`), in
  `env/mber_commit_and_patches.diff`.
- Stable in this environment: the original 63-trajectory run, and 48–52 trajectories per 8 h production run with flat
  GPU memory (41.3 GiB, JAX preallocation).

We did not isolate which package causes the memory growth in the newer environment (most likely torch).
