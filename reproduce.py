"""Run the recovered experiment using the exact documented input hashes."""
from pathlib import Path
import json
import argparse
from nids_research.expose_study import run_expose, sha256
from analyse_iforest import run as analyse

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--allow-different-data', action='store_true', help='Run as a new experiment, not an exact reproduction.')
    args = p.parse_args()
    root = Path(__file__).resolve().parent
    manifest = json.loads((root/'manifests/thursday_original.json').read_text(encoding='utf-8'))
    monday = root/'data/raw/Monday-WorkingHours.pcap_ISCX.csv'
    thursday = root/'data/raw/Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv'
    for path, key in [(monday, 'monday_sha256'), (thursday, 'thursday_sha256')]:
        if not path.is_file():
            raise SystemExit(f'Fehlende Datei: {path}')
        actual = sha256(path)
        print(f'{path.name}\nSHA-256: {actual}\nOriginal: {manifest[key]}')
        if actual != manifest[key] and not args.allow_different_data:
            raise SystemExit('Abweichende Prüfsumme. Originalversion suchen; alternativ --allow-different-data nur für einen neuen Versuch verwenden.')
    folder = run_expose(monday, thursday_csv=thursday, seeds=10, train_n=20000, sample_n=5000, split_seed=2026, out_root=root/'results/expose_runs')
    analyse(folder/'metrics.csv', folder/'gruppen_fpr.csv', folder/'auswertung', 10000)
    print(f'Ergebnisse: {folder}')

if __name__ == '__main__':
    main()
