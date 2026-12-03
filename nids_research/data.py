"""CSV parsing, metadata separation, leakage controls."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

LABEL_NAMES={"label","class"}
META_NAMES={"timestamp","flow id","source ip","destination ip","src ip","dst ip",
            "source port","destination port","src port","dst port"}
def normalized(name):return " ".join(str(name).strip().lower().replace("_"," ").split())
def load_csv(paths, chunksize=50000, max_rows=300000):
    frames=[]; count=0
    for path in paths:
        for chunk in pd.read_csv(path, chunksize=chunksize, low_memory=False, encoding="utf-8-sig", on_bad_lines="warn"):
            chunk.columns=[str(c).strip() for c in chunk.columns]
            frames.append(chunk.iloc[:max_rows-count].copy())
            count+=len(frames[-1])
            if count>=max_rows:break
        if count>=max_rows:break
    if not frames:raise ValueError("No CSV rows")
    df=pd.concat(frames,ignore_index=True)
    if len(set(map(normalized,df.columns)))!=len(df.columns):
        raise ValueError("Duplicate normalized column names")
    return df

def inspect(df):
    return {"rows":len(df),"columns":list(df.columns),"nulls":df.isna().sum().astype(int).to_dict(),
            "duplicates":int(df.duplicated().sum()),
            "labels":{str(c):df[c].astype(str).value_counts().to_dict()
                      for c in df if normalized(c) in LABEL_NAMES},
            "numeric_infinite":{str(c):int(np.isinf(pd.to_numeric(df[c],errors="coerce").to_numpy(dtype=float)).sum())
                                for c in df if pd.api.types.is_numeric_dtype(df[c])}}

def extract_benign(df):
    labels=[c for c in df if normalized(c) in LABEL_NAMES]
    if len(labels)!=1:raise ValueError("Exactly one label column required")
    benign=df.loc[df[labels[0]].astype(str).str.strip().str.casefold()=="benign"].copy()
    if benign.empty:raise ValueError("No BENIGN rows")
    return benign

def features(df):
    cols=[c for c in df if normalized(c) not in LABEL_NAMES|META_NAMES]
    X=df[cols].apply(pd.to_numeric,errors="coerce")
    # No global imputation: drop invalid rows and document loss.
    X=X.replace([np.inf,-np.inf],np.nan)
    cols=[c for c in X if X[c].notna().any()]
    X=X[cols].dropna(axis=0)
    if not len(cols):raise ValueError("No usable features")
    return X.astype("float64")

def hash_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()

def split_indices(n, train_fraction=.5, calibration_fraction=.25):
    if not 0<train_fraction<1 or not 0<calibration_fraction<1 or train_fraction+calibration_fraction>=1:
        raise ValueError("Invalid split fractions")
    a=int(n*train_fraction);b=int(n*(train_fraction+calibration_fraction))
    if min(a,b-a,n-b)<10:raise ValueError("Insufficient samples per split")
    return slice(0,a),slice(a,b),slice(b,n)

def deduplicate_across_splits(X, fractions):
    # First occurrence wins, ensuring no identical feature vector crosses splits.
    X=X.drop_duplicates(keep="first")
    return (X.iloc[s] for s in split_indices(len(X),*fractions))
