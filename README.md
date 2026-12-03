# Isolation Forest – FPR Stability under Traffic Mixture Shift

Research repository accompanying a bachelor's thesis in Cybersecurity
at Technische Hochschule Mannheim.

## Research objective

Investigation of the stability of a calibrated false positive rate
of an Isolation Forest network intrusion detection system under
changing proportions of legitimate network traffic.

Dataset: CIC-IDS2017.

## Main results

Mean false positive rates across ten repetitions:

| Mixture | Web / DNS / Other | Target 1% | Target 5% |
|---|---|---:|---:|
| M0 | 60 / 20 / 20 | 1.006% | 4.970% |
| M1 | 80 / 10 / 10 | 1.164% | 5.760% |
| M2 | 40 / 40 / 20 | 0.928% | 4.254% |
| M3 | 40 / 10 / 50 | 0.616% | 4.100% |

## Repository structure

- nids_research/: experimental source code
- manifests/: recovered experiment metadata
- results/original/: original October experiment results
- results/october_audit/: statistical reanalysis and figures
- data/: dataset preparation instructions
- docs/: previous repository documentation

## Environment

Python 3.13.5 was used for the December statistical reanalysis.

Install dependencies:

    python -m pip install -r requirements_reproduktion.txt

The complete package environment is documented in
requirements_october_audit_lock.txt.

## Statistical reanalysis

The original experiment results can be analysed without downloading
the raw CIC-IDS2017 dataset:

    python analyse_iforest_audit.py --run-dir results/original/expose_runs/20261020T001503_590510Z --out local_runs/october_audit

This command was successfully tested on 2026-12-03.

## Reproducibility status

The original October experiment results and experimental source code
have been recovered. The statistical reanalysis was successfully
executed using the recovered measurements.

Full model retraining has not yet been verified in this repository
state. The November reproduction outputs and some supplementary
experiment modules and manifests are currently missing.

Earlier documentation is retained for provenance and may reference
files that are not currently included.

Raw network traffic datasets are not distributed in this repository.

## Historical documentation

The docs/ directory contains documentation from earlier project
stages. Some referenced files and supplementary November results
are not included in the current repository.

The root README describes the current repository state.

## Original experimental results

The recovered October main experiment is available at:

[Original results](results/original/expose_runs/20261020T001503_590510Z/)

[Statistical reanalysis](results/october_audit/)

[Recovery notes](RECOVERED_RESULTS.md)

