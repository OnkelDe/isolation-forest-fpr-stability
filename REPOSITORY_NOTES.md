# Packaging and provenance

This repository is a publication-oriented copy of the digital supplement in the final thesis package. It does not replace the full submitted supplement. No Python source or experimental CSV values were edited. Raw input data, the thesis PDF, the LaTeX draft proposal and submission documents are excluded. No license is selected pending author/supervisor decision.

Machine-local paths were normalized in the following JSON documents; the complete original versions remain in the submission package. All other fields were preserved:

- `manifests/thursday_original.json`
- `manifests/monday_original.json`
- `results/dedup_runs/20261128T163528_050143Z/manifest.json`
- `results/expose_runs/20261128T163432_173778Z/manifest.json`
- `results/expose_runs/20261128T163432_173778Z/auswertung/HINWEISE.json`
- `grouped/results/manifest.json`

The following byte-identical presentation copies were omitted to keep the package within GitHub's browser upload limit; their data remain in the canonical file listed after the arrow:

- `grafiken_audit/abb_gepaarte_differenzen.png` → `results/expose_runs/20261128T163432_173778Z/auswertung/abb_gepaarte_differenzen.png`
- `grafiken_audit/HINWEISE.json` → `results/expose_runs/20261128T163432_173778Z/auswertung_audit/HINWEISE.json`
- `grafiken_audit/rekalibrierung_vergleiche.csv` → `results/expose_runs/20261128T163432_173778Z/auswertung_audit/rekalibrierung_vergleiche.csv`
- `grafiken_audit/gruppen_zusammenfassung.csv` → `results/expose_runs/20261128T163432_173778Z/auswertung/gruppen_zusammenfassung.csv`
- `grafiken_audit/abb_rekalibrierung.png` → `results/expose_runs/20261128T163432_173778Z/auswertung/abb_rekalibrierung.png`
- `grafiken_audit/gepaarte_rohwerte.csv` → `results/expose_runs/20261128T163432_173778Z/auswertung/gepaarte_rohwerte.csv`
- `grafiken_audit/gruppen_rohwerte.csv` → `results/expose_runs/20261128T163432_173778Z/auswertung/gruppen_rohwerte.csv`
- `grafiken_audit/gepaarte_vergleiche.csv` → `results/expose_runs/20261128T163432_173778Z/auswertung_audit/gepaarte_vergleiche.csv`
- `grafiken_audit/rekalibrierung_rohwerte.csv` → `results/expose_runs/20261128T163432_173778Z/auswertung_audit/rekalibrierung_rohwerte.csv`
- `grafiken_audit/deskriptiv.csv` → `results/expose_runs/20261128T163432_173778Z/auswertung/deskriptiv.csv`
- `grafiken_roc_pr/donnerstag_rekalibrierung.csv` → `zusatzanalyse/donnerstag_rekalibrierung.csv`
- `grafiken_roc_pr/feature_audit.json` → `zusatzanalyse/feature_audit.json`
- `grafiken_roc_pr/auc.csv` → `zusatzanalyse/auc.csv`
- `grafiken_roc_pr/m4.csv` → `zusatzanalyse/m4.csv`

The older `README_Recovery.md`, `README_Beilage.md` and `V3_README.md` document previous recovery stages. Use the root README for current instructions. The repository packaging was checked for Python syntax and the audited statistical analysis was smoke-tested against archived CSVs; the full model experiments were not repeated solely for packaging.
