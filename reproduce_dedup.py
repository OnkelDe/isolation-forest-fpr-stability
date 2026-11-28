"""Reproduce Thursday full-row duplicate sensitivity; preserve raw input."""
from pathlib import Path
import json
import pandas as pd
from nids_research.expose_study import run_expose, sha256

def main():
    root=Path(__file__).resolve().parent
    ref=json.loads((root/'manifests/thursday_original.json').read_text(encoding='utf-8'))
    monday=root/'data/raw/Monday-WorkingHours.pcap_ISCX.csv'
    thursday=root/'data/raw/Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv'
    for path,key in [(monday,'monday_sha256'),(thursday,'thursday_sha256')]:
        if sha256(path)!=ref[key]:
            raise ValueError(f'SHA-256 mismatch: {path}')
    df=pd.read_csv(thursday,low_memory=False,encoding='utf-8-sig')
    dedup=df.drop_duplicates()
    dst=root/'data/raw/Thursday-deduplicated.csv'
    dedup.to_csv(dst,index=False)
    print(f'Original: {len(df)}, deduplicated: {len(dedup)}')
    folder=run_expose(monday,thursday_csv=dst,seeds=10,train_n=20000,sample_n=5000,split_seed=2026,out_root=root/'results/dedup_runs')
    print(folder)

if __name__=='__main__':
    main()
