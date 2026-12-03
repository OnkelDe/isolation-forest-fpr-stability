# Digitale Beilage zur Bachelorarbeit

Betreuungsfassung 28.11.2026. Die Dateien dokumentieren die Reproduktion der ursprünglichen Versuchsreihen und die nachträglichen Zusatzanalysen. Historische Seed-Rohwerte standen nicht mehr zur Verfügung; die berichteten Aggregatwerte wurden mit den identischen Rohdaten wiederhergestellt.

## Inhalt
- `nids_research/`: ursprünglicher wiederhergestellter Forschungsquellcode.
- `manifests/`: ursprüngliche Oktober-Manifeste.
- `results/expose_runs/`: Reproduktion inkl. CSV-Rohresultaten, Laufmanifest, Datenprüfung und explorativer Statistik.
- `results/dedup_runs/`: Sensitivitätsanalyse der Donnerstagsdatei.
- `grouped/`: Feature-Hash-Split-Experiment und Ergebnisse.
- `zusatzanalyse.py`, `zusatzanalyse/`: M4, Feature-Hash-Audit, ROC-AUC, AP und alternative Donnerstagsschwellen.

## Reproduktion
Die zwei CSV-Dateien aus dem originalen CIC-IDS2017 MachineLearningCSV.zip (https://www.unb.ca/cic/datasets/ids-2017.html) müssen unverändert unter `data/raw/` liegen:
- Monday-WorkingHours.pcap_ISCX.csv
- Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv

Die Skripte prüfen die SHA-256-Prüfsummen gegen die ursprünglichen Laufmanifeste. Die Rohdaten werden wegen ihrer Größe nicht mitgeliefert.

Für die dokumentierte Reproduktionsumgebung Python 3.13.5 verwenden. In einer virtuellen Umgebung:
```sh
python -m pip install -r requirements_reproduktion.txt
python reproduce.py
python reproduce_dedup.py
python -m grouped.feature_grouped_sensitivity data/raw/Monday-WorkingHours.pcap_ISCX.csv
python zusatzanalyse.py --monday data/raw/Monday-WorkingHours.pcap_ISCX.csv --thursday data/raw/Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv --out results/zusatzanalyse_neu
```
`requirements.txt` enthält die rekonstruierte ursprüngliche Python-3.11-Umgebung. Die statistischen Zusatzpakete wurden später ergänzt. Bereits gespeicherte Ergebnisse nicht überschreiben; neue Ergebnisse getrennt archivieren. Die Dateipfade in historischen Manifesten können rechnerabhängig sein.

Die Zeit-/Sitzungsabhängigkeit der Flows ist nicht vollständig prüfbar. Der Seed-Bootstrap ist kein Block-Bootstrap. Die zusätzliche Hash-Gruppierung prüft identische Hashes vor Imputation, nicht reale Sitzungsunabhängigkeit.

## Audit V2
Originalskripte und bestehende Ergebnisdateien bleiben unverändert. Die auditierte Statistik steht in `analyse_iforest_audit.py` und im neuen Unterordner `auswertung_audit/` des reproduzierten Hauptlaufs. Sie verwendet ganzzahlige FP-Differenzen für Wilcoxon und Holm getrennt je Verfahren und Testfamilie. `m4_audit.py` verifiziert die M0/M4-Fehlalarmzahlen und wertet den vollständigen festen Testpool mit denselben Modellen und M0-Schwellen aus. Die CSV-Dateien in `m4_audit/` enthalten sämtliche Gruppen- und Seed-Werte. Ausführung aus dem Wurzelverzeichnis der Beilage:
```sh
python analyse_iforest_audit.py --run-dir results/expose_runs/20261128T163432_173778Z --out results/expose_runs/20261128T163432_173778Z/auswertung_audit
python m4_audit.py --monday data/raw/Monday-WorkingHours.pcap_ISCX.csv --out m4_audit
```
