# Runtime benchmark of de novo nanobody (VHH) design workflows: BoltzGen, mBER, RFantibody

This repository holds the code, configurations, logs and result tables for the runtime measurements in
*From Emerging Methods to a Common Protocol for De Novo sdAb Design Evaluation* (mAbs, in revision; see
`CITATION.cff`). Anyone with a 48 GB GPU can rerun the full benchmark and regenerate every number and figure.

## What was measured

Three open-source VHH design workflows, each run **as shipped** (its default VHH protocol, framework and filter), on
the same target and hardware, under the same timing rules:

| | |
|---|---|
| Target | human PD-L1, PDB 5JDS chain A, residues 18–132 (`inputs/pdl1_cropped.pdb`); hotspot Tyr56 |
| Hardware | one NVIDIA L40S (46 GB) per run |
| Budget | 8 GPU-hours per run, 3 seeds per workflow (1001, 2002, 3003), 9 runs |
| Counted | every attempt, every generated design and every design passing the workflow's own filter, with time stamps; model loading, compilation and failed attempts are inside the measured time |

| Workflow | Version | Unit of work | Accepted in 8 GPU-h (mean ± SD, 3 seeds) | GPU-h per accepted design (pooled) |
|---|---|---|---|---|
| BoltzGen | 0.3.2 | 50 designs | 179 ± 28 | 0.044 |
| mBER | commit 031d54f | one trajectory (up to 10 sequences) | 53 ± 21 | 0.150 |
| RFantibody | commit efe4b90 | 10 backbones x 10 sequences | 26 ± 16 | 0.307 |

"Accepted" means passing **that workflow's own** default filter; the filters differ (`docs/protocol.md`), so these are
resource measurements under stated settings, not a ranking of methods, and say nothing about experimental hit rates.

## Repository map

| Path | Content |
|---|---|
| `docs/reproduce.md` | **The full rerun, step by step** |
| `docs/protocol.md` | Target, frameworks, settings, seeds, filters, timing rules, budget mode, results |
| `docs/data_dictionary.md` | Every file and column in `results/` |
| `docs/mber_version.md` | Which mBER commit and environment, and why |
| `scripts/run/` | One run script per workflow (`mber.sh`, `rfantibody.sh`, `boltzgen.sh`), `dryruns.sh`, `production.sh` (prints the 9 production commands) |
| `scripts/bench/` | Timing and GPU logging (`lib.sh`), per-unit event log, own-filter scripts, seeding wrappers, end-of-run consistency check, design collection, `build_results.py` (logs/ → results/) |
| `scripts/` | Target preparation (`make_crop.py`, `identify_target_pdb.sh`, `compare_ca_to_pdb_entries.py`); `check_public.py` (scan of the published files for site and personal details) |
| `configs/`, `inputs/` | mBER settings, BoltzGen design spec, the target structure |
| `setup/` | `tools.lock` (workflow commits and patches), `fetch_tools.sh`, one install script per workflow |
| `env/` | Site settings (`site.env`), runtime variables, environment locks, tool commits, local patches, weight checksums |
| `analysis/` | Loaders (`bench_data.py`) and the executed notebook (`benchmark_report.ipynb`); Figures S1 and S2 of the manuscript in seaborn's default style (`figure_s1.py`, `figure_s2.py` → `figures/Figure_S*.png/.pdf`; same data and content as the manuscript's versions) and their data (`export_stage_times.py`, `export_cumulative.py` → `figures/*.csv`); BoltzGen scaffold table (`boltzgen_scaffolds.py`); their plot style (`plot_style.py`, `fonts/`); environment (`pyproject.toml`, `uv.lock`) |
| `results/<run_id>/` | Per run: timing, events, GPU trace, run parameters (`run.txt`), consistency check, per-unit tables, every generated design with its filter metrics (`designs.tsv`). Structures and console logs are not included (a rerun regenerates them) |

## Requirements

- `conda` and `uv`: both installed as executables and on `PATH` (check: `conda --version && uv --version`).

## Quick start

```bash
# 0. edit env/site.env if needed (environment names, cache directory)
bash setup/fetch_tools.sh && bash setup/install_rfantibody.sh && bash setup/install_mber.sh && bash setup/install_boltzgen.sh   # step 1
CUDA_VISIBLE_DEVICES=0 bash scripts/run/dryruns.sh          # step 2: one unit per workflow (~20 min)
bash scripts/run/production.sh                              # step 3: prints the 9 runs (8 GPU-h each); run each with CUDA_VISIBLE_DEVICES=<gpu>
# step 4: tables and figures from your runs (without BENCH_RESULTS the notebook reads our published results/)
BENCH_RESULTS=logs uv run --project analysis jupyter nbconvert --to notebook --execute --inplace analysis/benchmark_report.ipynb
```

## Licences

- Code (scripts, run scripts, configuration, notebook code): MIT, see `LICENSE`.
- Data, figures and documentation (`results/`, `analysis/figures/`, notebook outputs, `docs/`): CC BY 4.0, see
  `LICENSE-DATA.md`.
- The three workflows, their model weights and the files they generate keep their own licences (all three workflows
  are MIT; weights have their own terms): see `THIRD_PARTY.md`.

## Citation

Please cite the article in `CITATION.cff`.

## Acknowledgements

Bartosz Janusz ran the original manuscript mBER run (summarised in `docs/protocol.md`) and identified the mBER
commit and environment used here (`docs/mber_version.md`).

## Tested

The procedure in `docs/reproduce.md` was checked on 2026-12-22 on the original machine, from a copy of this
repository with an empty home directory and new environments: `setup/` installed all three workflows (the mBER
environment's `pip freeze` matched the benchmark's; all weight checksums matched), the dry runs of step 2 passed their
consistency checks, and step 4 reproduced the published tables and the data of Figures S1 and S2 exactly.
