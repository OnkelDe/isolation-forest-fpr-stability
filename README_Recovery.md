# Wiederherstellung der Bachelorarbeit – Isolation Forest

Die drei Forschungs-/Analyseskripte und die beiden Laufmanifeste wurden unverändert aus der Dateibibliothek wiederhergestellt. `reproduce.py`, Paketstruktur und requirements.txt sind neu. Python 3.11.9, NumPy 2.2.6, pandas 2.3.3 und scikit-learn 1.7.2 stammen aus dem ursprünglichen Manifest; SciPy und Matplotlib wurden für die ergänzende Analyse neu festgelegt (ursprüngliche Versionen unbekannt).

## Originaldaten

https://www.unb.ca/cic/datasets/ids-2017.html

MachineLearningCSV.zip herunterladen und diese beiden unveränderten Dateien unter data/raw/ ablegen:
- Monday-WorkingHours.pcap_ISCX.csv
- Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv

Die SHA-256-Prüfsummen werden vor dem Lauf gegen das ursprüngliche Manifest geprüft. Abweichende Prüfsummen bedeuten keine byteidentische Reproduktion. Nur mit bewusst gewähltem --allow-different-data darf ein neuer Versuch auf anderen Daten ausgeführt werden.

## Windows PowerShell (im entpackten Ordner)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reproduce.py
```

Falls der Python Launcher fehlt: Python 3.11 installieren oder `python` statt `py -3.11` verwenden, nachdem die Version geprüft wurde.

## Resultate

Den gesamten neuen Ordner results/expose_runs/ inklusive CSVs, Manifest, Datenprüfung und auswertung/ archivieren. Die erzeugten Werte mit der Thesis abgleichen, nicht vorab als identisch annehmen. Insbesondere ist die gesonderte Donnerstag-Duplikat-Sensitivitätsanalyse nicht in den drei wiederhergestellten Skripten enthalten und muss separat rekonstruiert und nachgerechnet werden. Ein Seed-Bootstrap ist kein zeitlicher Block-Bootstrap. Die Wilson-Intervalle in core.py werden im Hauptversuch nicht als validierte Intervalle ausgegeben.

Keine Original-Rohdaten oder verlorenen historischen Ergebnisdateien sind enthalten.
