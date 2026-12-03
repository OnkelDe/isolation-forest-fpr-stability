"""Main reproducible experiment pipeline."""
import argparse, datetime as dt, json, platform, time, uuid
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
import sklearn, scipy, matplotlib
import matplotlib.pyplot as plt
from .data import load_csv, inspect, extract_benign, features, split_indices, hash_file
from .core import fit_forest, anomaly_scores, calibrate, evaluate

def run(paths, config_path, output_root="results", synthetic=False):
    started=time.time()
    cfg=yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    if not isinstance(cfg,dict):raise ValueError("Config must be mapping")
    eid=dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"_"+uuid.uuid4().hex[:8]
    out=Path(output_root)/eid;out.mkdir(parents=True)
    (out/"config.yaml").write_text(yaml.safe_dump(cfg),encoding="utf-8")
    df=load_csv(paths,cfg["chunksize"],cfg["max_rows"])
    quality=inspect(df)
    (out/"data_quality.json").write_text(json.dumps(quality,indent=2,default=str),encoding="utf-8")
    benign=extract_benign(df)
    # If timestamps parse reliably, sort; otherwise preserve CSV order and flag.
    tcols=[c for c in benign if c.strip().lower()=="timestamp"]
    chronological=False
    if tcols:
        times=pd.to_datetime(benign[tcols[0]],errors="coerce",dayfirst=True)
        if times.notna().all():
            benign=benign.assign(__time=times).sort_values("__time",kind="stable").drop(columns="__time")
            chronological=True
    X=features(benign)
    # Duplicate removal BEFORE splitting, never learn a transform on test data.
    X=X.drop_duplicates(keep="first")
    train_s,cal_s,test_s=split_indices(len(X),cfg["train_fraction"],cfg["calibration_fraction"])
    train,cal,test=X.iloc[train_s],X.iloc[cal_s],X.iloc[test_s]
    model=fit_forest(train,seed=cfg["seed"],n_estimators=cfg["n_estimators"],max_samples=cfg["max_samples"])
    cal_scores=anomaly_scores(model,cal)
    rows=[]; thresholds={}
    for alpha in cfg["target_fprs"]:
        c=calibrate(cal_scores,alpha);thresholds[str(alpha)]=c
        def add(scenario, strength, arr):
            metrics=evaluate(anomaly_scores(model,arr),c)
            rows.append({"scenario":scenario,"strength":strength,**metrics})
        add("baseline",0,test)
        # Temporal slices are sequential subsets; not independent of full baseline.
        for i,part in enumerate(np.array_split(np.arange(len(test)),3)):
            if len(part):add(f"temporal_segment_{i+1}",0,test.iloc[part])
        # Profile: above/below training median of one feature, purely descriptive grouping.
        profile_col=train.columns[0];median=float(train[profile_col].median())
        for label,mask in [("profile_low",test[profile_col]<=median),("profile_high",test[profile_col]>median)]:
            if mask.any():add(label,0,test.loc[mask])
        # Synthetic shift only on nonnegative features; feature specified beforehand.
        feat=cfg["shift_feature"]
        if feat in test and (test[feat]>=0).all():
            for strength in cfg["shift_strengths"]:
                shifted=test.copy()
                shifted[feat]=shifted[feat]*(1+float(strength))
                add("synthetic_multiplicative_"+feat,float(strength),shifted)
    pd.DataFrame(rows).to_csv(out/"metrics.csv",index=False)
    (out/"calibration.json").write_text(json.dumps(thresholds,indent=2),encoding="utf-8")
    fig,ax=plt.subplots(figsize=(9,5))
    for scenario,group in pd.DataFrame(rows).groupby("scenario"):
        ax.plot(group["target_fpr"]*100,group["fpr"]*100,marker="o",label=scenario)
    ax.set(xlabel="Target FPR (%)",ylabel="Observed benign FPR (%)",title="FPR by scenario")
    ax.legend(fontsize=7);fig.tight_layout();fig.savefig(out/"fpr.png",dpi=180);plt.close(fig)
    manifest={"id":eid,"synthetic":synthetic,"real_experiments_executed":not synthetic,
              "start_utc":dt.datetime.fromtimestamp(started,dt.timezone.utc).isoformat(),
              "duration_seconds":time.time()-started,"seed":cfg["seed"],
              "python":platform.python_version(),"pandas":pd.__version__,
              "numpy":np.__version__,"sklearn":sklearn.__version__,
              "scipy":scipy.__version__,"matplotlib":matplotlib.__version__,
              "chronological_timestamp_sort":chronological,
              "input_files":[{"path":str(p),"sha256":hash_file(p)} for p in paths],
              "n_train":len(train),"n_calibration":len(cal),"n_test":len(test),
              "warning":"Wilson CIs assume independent flows; temporal correlation can invalidate coverage."}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return out

def main():
    p=argparse.ArgumentParser()
    p.add_argument("csv",nargs="+")
    p.add_argument("--config",default="configs/default.yaml")
    p.add_argument("--out",default="results")
    args=p.parse_args()
    print(run(args.csv,args.config,args.out))
if __name__=="__main__":main()
