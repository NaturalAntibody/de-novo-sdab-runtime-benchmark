# Benchmark protocol

Fixed before the production runs; deviations are listed at the end.

## 1. Target and hotspot

| Item | Value |
|---|---|
| Structure | PDB **5JDS chain A** (human PD-L1 IgV domain), residues 18–132 (115 residues, no gaps), author numbering. This is the `PDL1.pdb` shipped with mber-open (md5 `81e36fce19a8e84b934a85647c4ac66f`), which the original mBER and RFantibody runs used. |
| Sequence | `AFTVTVPKDLYVVEYGSNMTIECKFPVEKQLDLAALIVYWEMEDKNIIQFVHGEEDLKVQHSSYRQRARLLKDQLSLGNAALQITDVKLQDAGVYRCMISYGGADYKRITVKVNA` |
| Crop | mBER's own truncation (residues within 25 Å of the hotspot; it does not use TMbed) keeps all 115 residues, so the "cropped" file `inputs/pdl1_cropped.pdb` (md5 `71373d7193b7e0292e1cc1414ddbb771`) has the original atoms and coordinates (B-factors zeroed). All three workflows get this file. Script: `scripts/make_crop.py`. |
| Hotspot | **Tyr56** (author A56). mBER and RFantibody: `A56`. BoltzGen uses 1-based sequence indices: binding site **index 39** (verified with `boltzgen check`). |

## 2. Frameworks and designed CDRs (each workflow's default)

| | mBER | RFantibody | BoltzGen |
|---|---|---|---|
| Framework | IGHV3-23-based VHH template | h-NbBCII10 (`scripts/examples/example_inputs/h-NbBCII10.pdb`, md5 `f4650f4d40876c5c52fc231852cda3d5`) | its four default nanobody scaffolds 7EOW, 7XL0, 8COH, 8Z8V (`example/nanobody_scaffolds/`), one drawn per design |
| Sequence | `EVQLVESGGGLVQPGGSLRLSCAASG*********WFRQAPGKEREF***********NADSVKGRFTISRDNAKNTLYLQMNSLRAEDTAVYYC************WGQGTLVTVSS` (`*` = designed) | `QVQLVESGGGLVQPGGSLRLSCAASGGSEYSYSTFSLGWFRQAPGQGLEAVAAIASMGGLTYYADSVKGRFTISRDNSKNTLYLQMNSLRAEDTAVYYCAAVRGYFMRLPSSHNFRYWGQGTLVTVS` (template; CDRs redesigned) | the four scaffold sequences (PDB entries above), designed positions replaced: table below |
| Designed CDR lengths | H1 9, H2 11, H3 12 (fixed) | H1 7, H2 6, H3 5–13 (H3 length sampled per backbone) | set per scaffold: positions removed, then 1–5 (H1, H2) and 1–12 or 1–14 (H3) residues inserted; table below |

**BoltzGen scaffolds** (settings from each scaffold's YAML in `example/nanobody_scaffolds/`; positions are 1-based
residue indices of the scaffold chain). Designs per scaffold are pooled over the three production runs; BoltzGen does
not record the scaffold, so each design is assigned by sequence alignment to the scaffolds
(`analysis/boltzgen_scaffolds.py`).

| Scaffold | Antibody | Scaffold length | Designed positions (res_index) | Removed before design | Insertions (residues at position) | Designs (3 runs) | Accepted | Designed VHH length |
|---|---|---|---|---|---|---|---|---|
| 7EOW | caplacizumab | 128 | 26..34,52..59,98..118 | 26..28,52..54,98..104 | 1..5 at 26, 1..5 at 52, 1..14 at 98 | 978 | 174 | 118–139 |
| 7XL0 | vobarilizumab | 121 | 26..33,51..57,97..110 | 26..28,51..53,97..102 | 1..5 at 26, 1..5 at 51, 1..12 at 97 | 952 | 91 | 112–131 |
| 8COH | gefurulimab | 126 | 26..33,51..58,97..115 | 26..28,51..53,97..103 | 1..5 at 26, 1..5 at 51, 1..14 at 98 | 965 | 149 | 116–137 |
| 8Z8V | ozoralizumab | 115 | 26..33,51..58,98..108 | 26..28,51..53,98..100 | 1..5 at 26, 1..5 at 51, 1..12 at 98 | 937 | 123 | 109–128 |
| not assigned | | | | | | 18 | 1 | 113–130 |

## 3. Workflow settings

### mBER (commit `031d54f`, see `docs/mber_version.md`)

Repository defaults of the VHH protocol (`vhh_settings_example.yml`, the configuration of the mBER paper run):

| Setting | Value |
|---|---|
| Filter ("accepted") | AF-Multimer evaluation of the designed complex: **ipTM ≥ 0.75 and pLDDT ≥ 0.70** (0–1 scale) |
| Language model | ESM2 650M; template monomer folding NanoBodyBuilder2 |
| Design | AF-Multimer models 1–4, 3 recycles; soft 65 / temp 25 / hard 0 iterations, PSSM semigreedy 10 x 10; schedule-free SGD lr 0.4; no Cys |
| Evaluation | AF-Multimer model 0, 3 recycles; AMBER relax on CPU |
| Early stopping | trajectory aborted if ipTM < 0.7 at 60% of the schedule |
| Designs per trajectory | the unique sequences of the last 10 PSSM steps (up to 10), each evaluated and accepted on its own |
| Stop | `num_accepted` set out of reach (1,000,000) and the run stopped at the budget; `max_trajectories` 10,000 |
| Seed | mBER has no seed option; `scripts/bench/mber_seeded.py` seeds numpy's global RNG (which draws each trajectory's seed) and `PYTHONHASHSEED`. Runs are **not** bit-reproducible (GPU non-determinism in JAX): the seed labels an independent replicate. |
| GPU memory | JAX default: preallocates 75% of the GPU (41 GiB of 46 on an L40S). A single process with preallocation off peaked at 15.8 GiB. |

### RFantibody (commit `efe4b90` + seed patch `env/rfantibody_patches.diff`)

| Setting | Value |
|---|---|
| RFdiffusion | `--design-loops H1:7,H2:6,H3:5-13 --diffuser-t 50 --hotspots A56 --deterministic`, checkpoint `RFdiffusion_Ab.pt` |
| ProteinMPNN | temperature 0.2, `--deterministic`, 10 sequences per backbone |
| RoseTTAFold2 | `--num-recycles 10 --hotspot-show-prop 0.1` |
| Filter ("accepted") | README "minimal filtering criteria": **interaction pAE < 10** and **target-aligned CDR RMSD < 2.0 Å** (design vs RF2 prediction). The optional Rosetta ddG filter is not used. `scripts/bench/rfab_filter.py` |
| Unit of work | chunk of 10 backbones x 10 sequences = 100 designs |
| Seed | upstream seeds are fixed (design *i* gets seed *i*; ProteinMPNN 42). The patch adds a run-level offset through `RFAB_RUN_SEED`: chunk *i* of run seed *S* uses *S*·10+*i*. Runs are bit-reproducible. |

### BoltzGen (0.3.2, pip)

| Setting | Value |
|---|---|
| Protocol | `nanobody-anything` (`inputs/boltzgen_pdl1_vhh.yaml`); steps `design`, `inverse_folding`, `folding`, `analysis`, `filtering`, each timed. No `design_folding` and no `affinity` step for this protocol (`use_affinity: false`). |
| Pipeline | as shipped in the PyPI 0.3.2 release: BoltzGen diffusion with its two default design checkpoints (`boltzgen1_diverse.ckpt`, `boltzgen1_adherence.ckpt`; designs split equally), BoltzIF inverse folding (`boltzgen1_ifold.ckpt`), Boltz-2 refolding (`boltz2_conf_final.ckpt`), analysis and filtering on the Boltz-2 metrics |
| Filter ("accepted") | `pass_filters` in `final_ranked_designs/all_designs_metrics.csv`, i.e. the hard thresholds of BoltzGen's filtering step (refolding RMSDs < 2.5 Å, no unknown residues, no designed Cys, no residue type above 30% of designed positions), **before** diversity selection |
| Unit of work | chunk of 50 designs (`--num_designs 50 --budget 10`; with fewer than 100 designs BoltzGen's default diffusion batch size is 1) |
| Seed | no seed option; every Python process is seeded at start-up through `scripts/bench/seed_site/sitecustomize.py` (`BENCH_SEED` = seed·1000 + chunk). Not bit-reproducible. |

## 4. Timing rules

- One run = one run script on one dedicated L40S, 8 CPUs. GPU-hours = the run's wall time.
- Host memory: 32 GB RAM is recommended for reruns; peak use (maximum resident set size of any step) was at most 14.2 GiB.
- Everything from job start counts: imports, model loading, JAX compilation (mBER recompiles for every trajectory,
  ~2.7 min of each ~9.6 min trajectory), failed and early-stopped attempts, AMBER relax, refolding and filtering.
  Weight downloads are never timed (weights are fetched beforehand; BoltzGen needs one untimed warm-up run).
- Each stage runs under `/usr/bin/time -v` (`scripts/bench/lib.sh`); GPU memory and utilisation are sampled every second.

## 5. Fixed GPU budget

Each run gets **8 GPU-hours**; the run script's last argument is the budget.

| Workflow | Unit | Budget enforcement | Lost at the end |
|---|---|---|---|
| mBER | trajectory | stopped (SIGTERM) at 8 h | the unfinished trajectory (its time still counts) |
| RFantibody | chunk of 100 | a new chunk starts only if elapsed + last chunk time ≤ budget | nothing; the job ends early and the unused time is not counted |
| BoltzGen | chunk of 50 | as RFantibody | as RFantibody |

`scripts/bench/events.py` writes one row per finished unit (finish time, attempts, generated, accepted), from which the
cumulative curves and time-to-k are read. At the end of each job `scripts/bench/check_run.py` checks that events,
the workflow's own output tables and the accepted structures agree (`check.txt`; the structures stay in `outputs/`).

## 6. Results (9 runs, 2026-12-18/19)

| run | units | generated | accepted (%) | GPU-h / accepted | GPU-h to 10 / 25 / 50 accepted |
|---|---|---|---|---|---|
| `bg_n50_b8h_s1001` | 26 chunks | 1,300 | 211 (16.2%) | 0.037 | 0.61 / 0.91 / 1.83 |
| `bg_n50_b8h_s2002` | 26 chunks | 1,300 | 166 (12.8%) | 0.048 | 0.61 / 1.52 / 2.73 |
| `bg_n50_b8h_s3003` | 25 chunks | 1,250 | 161 (12.9%) | 0.049 | 0.61 / 1.22 / 2.45 |
| `mber_b8h_s1001` | 48 trajectories | 433 | 43 (9.9%) | 0.186 | 1.73 / 4.85 / – |
| `mber_b8h_s2002` | 52 trajectories | 413 | 77 (18.6%) | 0.104 | 1.47 / 2.90 / 6.08 |
| `mber_b8h_s3003` | 49 trajectories | 431 | 40 (9.3%) | 0.200 | 3.07 / 5.15 / – |
| `rfab_10x10_b8h_s1001` | 24 chunks | 2,400 | 44 (1.8%) | 0.181 | 2.00 / 3.32 / – |
| `rfab_10x10_b8h_s2002` | 24 chunks | 2,400 | 16 (0.7%) | 0.500 | 4.67 / – / – |
| `rfab_10x10_b8h_s3003` | 24 chunks | 2,400 | 18 (0.8%) | 0.443 | 4.66 / – / – |

| Workflow | time per unit | peak GPU memory | mean GPU utilisation | distinct sequences / generated |
|---|---|---|---|---|
| BoltzGen | 18.4 min per 50 designs (22 s per design) | 6.2–7.1 GiB | 64–67% | 100% |
| mBER | 9.6 min per trajectory (~67 s per evaluated sequence) | 41.3 GiB (JAX preallocation) | 43–46% | 100% |
| RFantibody | 19.9 min per 100 designs (12 s per design) | 3.7–4.3 GiB | 78–79% | 98% |

The executed notebook (`analysis/benchmark_report.ipynb`) has all tables, the per-stage breakdown and the figures.

**The original manuscript's mBER run** (2026-03-26, same target, hotspot, settings and GPU model; stopped at 100
accepted): 63 trajectories (10 early-stopped), 568 sequences evaluated, **100 accepted** (17.6%), 11 h 20 min. Its
per-trajectory end times are reconstructed from the per-step durations in its log, scaled to the measured total
(the log is not part of this repository).

## 7. Deviations and notes

- RFantibody: hotspot A56 only. The original manuscript's RFantibody timings used A56, A115 and A123 and three layouts
  (20x5, 10x10, 5x20) without seeds; they are not re-measured here.
- mBER: pinned to the commit of the original manuscript run, with an exact environment (`docs/mber_version.md`).
- BoltzGen was installed from PyPI (0.3.2). Its git `main` branch (`tools/boltzgen`, used here only for the scaffold
  files) also reports version 0.3.2 but contains unreleased steps (SolubleMPNN inverse folding, ESMFold2 scoring) that
  the PyPI release does not have and that did not run here.
- The run scripts were made portable after the production runs (paths read from `env/site.env`); no setting changed.
  The production runs were started through a batch scheduler with the same scripts plus scheduler headers; `scripts/run/`
  holds them without those headers, and the scheduler's job IDs and job list are left out of `results/`.
