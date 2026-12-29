# Third-party software

None of these is redistributed here; `docs/reproduce.md` fetches them at the pinned versions.

| Workflow | Source | Version used | Code licence | Weights |
|---|---|---|---|---|
| mBER | https://github.com/manifoldbio/mber-open | commit `031d54fbb3533b06df27805061b2d05587a0dc06` + environment pins (`env/mber_commit_and_patches.diff`) | MIT | AlphaFold-Multimer parameters, NanoBodyBuilder2, ESM2 650M, fetched by mBER's `download_weights.sh`; each under its own licence (checksums: `env/mber_weights_md5.txt`) |
| RFantibody | https://github.com/RosettaCommons/RFantibody | commit `efe4b9040f051edc229e9318ead586ff76236c9b` + run-level seed patch (`env/rfantibody_patches.diff`) | MIT | RFdiffusion (antibody), ProteinMPNN, RoseTTAFold2 (antibody), fetched by `setup/install_rfantibody.sh` from https://files.ipd.uw.edu/pub/RFantibody/; if that fails: RFdiffusion from the third-party mirror https://huggingface.co/datasets/LevinHarness/rfantibody-assets, ProteinMPNN from https://github.com/dauparas/ProteinMPNN (`v_48_020.pt`, identical file); RoseTTAFold2 has no known alternative (`RF2_AB_URL` supplies one) (checksums: `env/rfantibody_weights_md5.txt`) |
| BoltzGen | https://pypi.org/project/boltzgen/ (https://github.com/HannesStark/boltzgen) | 0.3.2 (repository commit in `env/boltzgen_repo_commit.txt`, used for the nanobody scaffold files) | MIT | BoltzGen design and inverse-folding models and Boltz-2 (`boltzgen download all`), each under its own licence (checksums: `env/boltzgen_weights_sha256.txt`) |

Bundled for the figures: the DM Sans font (`analysis/fonts/`, SIL Open Font Licence 1.1, `OFL.txt`).

The target structure is derived from PDB entry 5JDS (RCSB PDB, CC0) via the `PDL1.pdb` file distributed with mber-open.
