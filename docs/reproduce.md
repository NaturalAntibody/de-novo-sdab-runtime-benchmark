# Rerunning the benchmark

One procedure, in the order you run it. Steps 1–2 check the installation before the ~72 GPU-hours of step 3.

| Step | What | Needs | Time |
|---|---|---|---|
| 1 | Install the three workflows and download weights | Linux, conda, uv, network | ~1 h + downloads (~60 GB) |
| 2 | Dry run: one unit per workflow | 1 GPU with ≥ 46 GB | ~20 min |
| 3 | Production: 3 workflows x 3 seeds x 8 GPU-h | 1–4 GPUs | 72 GPU-h |
| 4 | Analysis notebook → tables and figures | CPU | minutes |

Every run uses one GPU, selected with `CUDA_VISIBLE_DEVICES`, e.g. `CUDA_VISIBLE_DEVICES=0 bash scripts/run/mber.sh <args>`.
Run every command from the repository root.

## 0. Site settings

Edit `env/site.env`: `CONDA_EXE` (conda executable; only needed if `conda` is not on `PATH`), `MBER_ENV` and `BG_ENV` (conda environment names, default `mber` and `bg`; the install scripts refuse to replace an environment that already exists, e.g. one from mBER's own instructions, which is also called `mber`), `BENCH_CACHE` (weights and caches, outside the
repository).

## 1. Install

The workflows go into `tools/` (not part of this repository), at the commits in `setup/tools.lock`; exact package
versions are in `env/`. Needs git, conda, [uv](https://docs.astral.sh/uv/), wget and network access.

```bash
bash setup/fetch_tools.sh          # clone the three workflows at the pinned commits, apply the local patches
bash setup/install_rfantibody.sh   # uv env from env/rfantibody_uv.lock; weights -> tools/RFantibody/weights (checksummed)
bash setup/install_mber.sh         # conda env $MBER_ENV from env/mber_conda_env.yml; weights -> ~/.mber (checksummed)
bash setup/install_boltzgen.sh     # conda env $BG_ENV from env/boltzgen_pip_freeze.txt; weights -> $BENCH_CACHE (checksummed)
```

What the scripts do, and why:

- **mBER** (commit `031d54f`, see `docs/mber_version.md`): the environment is the exported benchmark environment;
  mBER itself is installed from the clone without dependencies. The weight script must run inside the environment
  (ESM2 is fetched with `transformers`); `env/mber_runtime.env` sets `HF_HUB_OFFLINE=1` for the timed runs.
- **RFantibody** (commit `efe4b90` + seed patch `env/rfantibody_patches.diff`): `uv sync --frozen` from the benchmark's
  lock file. The install script fetches the three weight files the benchmark uses, from files.ipd.uw.edu or, for RFdiffusion_Ab and ProteinMPNN, a checksummed mirror; `RF2_AB_URL` adds a source for RF2_ab.
- **BoltzGen** (0.3.2 from PyPI, environment `env/boltzgen_pip_freeze.txt`; conda record `env/bg_conda_env.yml`): the
  clone only provides the nanobody scaffold files. Python 3.12.16 comes from conda-forge; our environment took the same
  version from Anaconda's `defaults` channel, which the scripts avoid (its terms of service restrict commercial use). The script validates the design spec: the binding site must be
  TYR at sequence index 39 (author residue Tyr56). All weights are fetched at install (`boltzgen download all`);
  the dry-run script still starts with an untimed warm-up job, so the timed dry run contains no first-run effects.

## 2. Dry run

```bash
CUDA_VISIBLE_DEVICES=0 bash scripts/run/dryruns.sh   # mBER 1 trajectory, RFantibody 1x1, BoltzGen warm-up + 1 design, one after another
```
Each run writes `logs/<run_id>/` (and raw outputs to `outputs/<run_id>/`). Expected: `check.txt` says `check=ok`;
`timing.tsv` has one row per stage with `exit_code` 0. On an L40S: mBER ~11–12 min, RFantibody ~1–2 min, BoltzGen ~2.5 min
plus a ~2.5 min warm-up.

## 3. Production

```bash
BUDGET_H=8 BG_N=50 bash scripts/run/production.sh   # prints the 9 run commands
CUDA_VISIBLE_DEVICES=0 bash scripts/run/mber.sh mber_b8h_s1001 1001 10000 1000000 8   # the first of them, on GPU 0
```
Seeds 1001, 2002, 3003. Each run takes 8 h plus up to ~1 h (start-up, last unit, post-processing) on a GPU of its own;
runs may go in parallel on different GPUs of one machine (they then share only its CPUs and disk). Each run ends with the consistency
check (`check.txt`). Then collect every design and the accepted structures into `logs/<run_id>/`:
```bash
for d in logs/*_b8h_s*; do r=$(basename $d); python3 scripts/bench/collect_designs.py ${r%%_*} logs/$r outputs/$r; done
```

## 4. Analysis

```bash
# uv creates the analysis environment from analysis/uv.lock on first use (Python 3.13, matplotlib 3.11.2)
BENCH_RESULTS=logs uv run --project analysis jupyter nbconvert --to notebook --execute --inplace analysis/benchmark_report.ipynb
```
The notebook writes the data of Figures S1 and S2 (`analysis/figures/*.csv`) and draws both figures
(`analysis/figures/Figure_S1.*`, `Figure_S2.*`) with `analysis/figure_s1.py` and `analysis/figure_s2.py`. Without `BENCH_RESULTS` the notebook reads `results/`, i.e. our published runs, so the same notebook compares a
rerun with the published numbers. Expect run-to-run spread: mBER and BoltzGen are not bit-reproducible, and accepted
counts vary between seeds by 2–3x for mBER and RFantibody.
