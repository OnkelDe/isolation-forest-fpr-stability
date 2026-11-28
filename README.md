# Isolation Forest – FPR stability under traffic mixture shift

Research code and experimental evidence accompanying the bachelor thesis *Stabilität der kalibrierten Fehlalarmrate eines Netzwerk-IDS mit Isolation Forest bei verändertem legitimem Netzwerkverkehr* (Cyber Security, Hochschule Mannheim).

## Research question

How does the empirically calibrated false positive rate (FPR) of an Isolation Forest change when the composition of legitimate network traffic changes, while the fitted detector and decision threshold remain fixed within a run? This repository documents the controlled CIC-IDS2017 experiments and supplementary sensitivity analyses. It is an offline flow-based evaluation, not a production IDS.

## Main experiment

- CIC-IDS2017 Monday BENIGN flows; exact full-row duplicates removed before the fixed 60/20/20 port-stratified flow-level split (split seed 2026).
- 10 repetitions (run indices 0–9; model seeds 1000–1009), 20,000 training flows, 5,000 calibration flows and 5,000 test flows per mixture.
- 76 model features; training-only median imputation; 100 trees, `max_samples=256`.
- Web (destination ports 80/443), DNS (53), Other (remaining ports) are port-based proxies, not verified application labels.
- Target FPRs: 1% and 5%; fixed M0 threshold for the main comparisons.

| Mixture | Web / DNS / Other (%) | FPR at target 1% | FPR at target 5% |
|---|---|---:|---:|
| M0 | 60 / 20 / 20 | 1.006% | 4.970% |
| M1 | 80 / 10 / 10 | 1.164% | 5.760% |
| M2 | 40 / 40 / 20 | 0.928% | 4.254% |
| M3 | 40 / 10 / 50 | 0.616% | 4.100% |

Source: [reproduced summary CSV](results/expose_runs/20261128T163432_173778Z/zusammenfassung.csv). M4 (35.8/40.2/24.0) is an additional sample, not a general real-world traffic model.

## Repository contents

| Path | Purpose |
|---|---|
| `nids_research/` | Recovered original experiment code |
| `manifests/` | Original run parameters and input hashes (local paths redacted) |
| `results/expose_runs/20261128T163432_173778Z/` | Reproduced main experiment, including seed-level CSVs and audited statistics |
| `results/dedup_runs/` | Thursday full-row duplicate sensitivity |
| `analyse_iforest_audit.py` | Corrected paired statistical analysis; integer FP differences for Wilcoxon |
| `grouped/` | Feature-hash-grouped split sensitivity |
| `zusatzanalyse.py`, `zusatzanalyse/` | M4, Thursday recalibration, ROC and PR analysis |
| `m4_audit.py`, `m4_audit/` | M4 forecast and full test-pool comparison |
| `donnerstag_gallo/` | Thursday group decomposition and Gallo split sensitivity |
| `grafiken_audit/`, `grafiken_roc_pr/` | Distinct final plot exports |
| `data/` | Dataset instructions and SHA-256 hashes |

The historical seed-level result files were unavailable; the archived seed-level CSVs are from the documented reproduction, not recovered historical exports. The original analysis and `auswertung/` are retained for provenance; for statistical inference use `auswertung_audit/` and the audited analysis script instead. See [packaging notes](REPOSITORY_NOTES.md).

## Setup

Use Python **3.13.5** and the pinned reproduction environment. From the repository root on Windows (PowerShell):

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements_reproduktion.txt
```

On Linux/macOS use `python3.13 -m venv .venv` and `.venv/bin/python -m pip install -r requirements_reproduktion.txt`. The commands below assume the virtual environment is active. `requirements.txt` instead documents the reconstructed older environment; it is not the environment for reproducing the archived November results.

For model experiments, follow [the data instructions](data/README.md) first. The raw files are not distributed here.

## Reproduction commands

Recalculate the audited statistics from the archived CSVs (no raw data needed):

```sh
python analyse_iforest_audit.py --run-dir results/expose_runs/20261128T163432_173778Z --out local_runs/statistics
```

The following additional experiments require the original CSVs. Run them from a fresh extracted copy with the archived reference runs still the only directories in `results/expose_runs/` and `results/dedup_runs/`; the existing M4 and Thursday audit scripts select a reference directory using directory iteration. Do not add new runs to those folders first.

```sh
python -m grouped.feature_grouped_sensitivity data/raw/Monday-WorkingHours.pcap_ISCX.csv
python zusatzanalyse.py --monday data/raw/Monday-WorkingHours.pcap_ISCX.csv --thursday data/raw/Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv --out local_runs/additional
python m4_audit.py --monday data/raw/Monday-WorkingHours.pcap_ISCX.csv --out local_runs/m4
python -m donnerstag_gallo.thursday_groups --monday data/raw/Monday-WorkingHours.pcap_ISCX.csv --thursday data/raw/Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv --evidence . --out local_runs/thursday
python -m donnerstag_gallo.gallo_control --common66 --monday data/raw/Monday-WorkingHours.pcap_ISCX.csv --thursday data/raw/Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv --out local_runs/gallo
```

Re-run the full main experiment and duplicate sensitivity in a **separate copy** (new timestamped result directories):

```sh
python reproduce.py
python reproduce_dedup.py
```

`reproduce.py` also invokes the historical analysis; run the audited analysis on the newly produced directory for corrected Wilcoxon statistics.

## Interpretation and limitations

The fixed split and port-proxy mixture design quantify conditional FPR changes under controlled composition shifts. They do not demonstrate independence of network flows, chronological drift, population-level statistical guarantees, or sufficient attack detection in production. The Thursday evaluation is limited to the morning WebAttacks CSV. The Gallo comparison uses 66 shared features and one model seed: it is not an exact reproduction of the 67-feature TrafficLabelling baseline. Refer to [Gallo's original repository](https://github.com/2123783/isolation-forest-zero-day-scenario) and the [supplementary experiment documentation](donnerstag_gallo/README.md).

No software license has been selected for this repository.
