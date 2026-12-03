"""Controlled CIC-IDS2017 Monday port-mixture experiment for the bachelor's exposé.

Limitations: Flow-level stratified random split, no timestamps/session IDs in
MachineLearningCSV; results are exploratory until methodology is approved.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer

from .core import anomaly_scores, calibrate, evaluate

MIXTURES = {
    "M0": {"web": 0.60, "dns": 0.20, "other": 0.20},
    "M1": {"web": 0.80, "dns": 0.10, "other": 0.10},
    "M2": {"web": 0.40, "dns": 0.40, "other": 0.20},
    "M3": {"web": 0.40, "dns": 0.10, "other": 0.50},
}
GROUPS = ("web", "dns", "other")
EXCLUDE = {
    "label", "destination port", "source port", "source ip", "destination ip",
    "flow id", "timestamp", "src ip", "dst ip", "src port", "dst port",
    "fwd header length.1",   # redundant exported header; excluded a priori
}
ATTACKS = {
    "Brute Force": ("brute force",),
    "XSS": ("xss",),
    "SQL Injection": ("sql injection", "sql injection", "sqlinjection"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def group_by_port(df: pd.DataFrame) -> np.ndarray:
    ports = pd.to_numeric(df["Destination Port"], errors="coerce")
    if ports.isna().any():
        raise ValueError("Destination Port hat fehlende/nicht-numerische Werte: Zuordnung prüfen.")
    return np.where(ports.isin([80, 443]), "web", np.where(ports == 53, "dns", "other"))


def load_monday(path: Path):
    df = pd.read_csv(path, low_memory=False, encoding="utf-8-sig")
    df.columns = df.columns.str.strip()
    if not {"Label", "Destination Port"}.issubset(df.columns):
        raise ValueError("Montags-CSV muss Label und Destination Port enthalten.")
    labels = df["Label"].astype(str).str.strip()
    if not labels.str.casefold().eq("benign").all():
        raise ValueError("Montags-CSV enthaelt nicht-BENIGN Labels; Datenversion prüfen.")
    n_original = len(df)
    n_duplicates = int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)
    groups = group_by_port(df)
    audit = {
        "raw_rows": n_original,
        "exact_duplicates_removed": n_duplicates,
        "unique_rows": len(df),
        "group_counts": {g: int(np.sum(groups == g)) for g in GROUPS},
        "missing_cells": int(df.isna().sum().sum()),
        "nonfinite_numeric_cells": int(np.isinf(df.select_dtypes(include="number")).sum().sum()),
        "timestamp_present": any(c.strip().lower() == "timestamp" for c in df.columns),
        "flow_id_present": any(c.strip().lower() == "flow id" for c in df.columns),
    }
    return df, groups, audit


def split_fixed(groups: np.ndarray, seed: int = 2026):
    """One fixed flow-level split, stratified by port proxy. No temporal claim."""
    rng = np.random.default_rng(seed)
    sets = {name: [] for name in ("train", "calibration", "test")}
    for group in GROUPS:
        indices = rng.permutation(np.flatnonzero(groups == group))
        a = int(0.60 * len(indices))
        b = int(0.80 * len(indices))
        sets["train"].extend(indices[:a])
        sets["calibration"].extend(indices[a:b])
        sets["test"].extend(indices[b:])
    result = {name: np.array(sorted(indices), dtype=np.int64) for name, indices in sets.items()}
    assert len(set(result["train"]) & set(result["calibration"])) == 0
    assert len(set(result["train"]) & set(result["test"])) == 0
    assert len(set(result["calibration"]) & set(result["test"])) == 0
    assert sum(len(a) for a in result.values()) == len(groups)
    return result


def mixture_indices(pool_indices: np.ndarray, groups: np.ndarray, name: str,
                    n: int, rng: np.random.Generator) -> np.ndarray:
    if n < 10 or n % 10:
        raise ValueError("Stichprobengroessen muessen >= 10 und durch 10 teilbar sein.")
    mixture = MIXTURES[name]
    result = []
    for group in GROUPS:
        required = round(n * mixture[group])
        available = pool_indices[groups[pool_indices] == group]
        if len(available) < required:
            raise ValueError(
                f"{name}: {group} erfordert {required} Flows, verfuegbar {len(available)}."
            )
        result.append(rng.choice(available, required, replace=False))
    chosen = np.concatenate(result)
    rng.shuffle(chosen)
    assert len(np.unique(chosen)) == n
    return chosen


def feature_frame(df: pd.DataFrame):
    # The explicit feature selection is reproducible and label/port-free.
    cols = [c for c in df.columns if c.strip().lower() not in EXCLUDE]
    numeric = df[cols].apply(pd.to_numeric, errors="coerce")
    # Non-numeric columns never silently turn into all-missing predictors.
    usable = [c for c in cols if numeric[c].notna().any()]
    features = numeric[usable].replace([np.inf, -np.inf], np.nan).astype(np.float32)
    if not usable:
        raise ValueError("Keine numerischen Merkmale gefunden.")
    return features


def _convert_score(model, imputer, frame, indices):
    return anomaly_scores(model, imputer.transform(frame.iloc[indices]))


def run_expose(
    monday_csv: str | Path, *,
    out_root: str | Path = "results/expose_runs",
    seeds: int = 1,
    train_n: int = 100000,
    sample_n: int = 10000,
    split_seed: int = 2026,
    thursday_csv: str | Path | None = None,
):
    if not 1 <= seeds <= 10:
        raise ValueError("seeds muss zwischen 1 und 10 liegen.")
    if train_n % 10 or sample_n % 10 or train_n < 10 or sample_n < 10:
        raise ValueError("train_n und sample_n muessen positive Vielfache von 10 sein.")
    monday_csv = Path(monday_csv)
    if not monday_csv.is_file():
        raise FileNotFoundError(monday_csv)
    start = time.time()
    folder = Path(out_root) / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    folder.mkdir(parents=True, exist_ok=False)

    df, groups, audit = load_monday(monday_csv)
    parts = split_fixed(groups, seed=split_seed)
    X = feature_frame(df)
    # Feature choice only from train split: exclude any feature without valid train values.
    training_pool = X.iloc[parts["train"]]
    feature_cols = [c for c in X.columns if training_pool[c].notna().any()]
    X = X[feature_cols]
    assert "Destination Port" not in feature_cols and "Label" not in feature_cols
    audit["feature_count"] = len(feature_cols)
    audit["split_group_counts"] = {
        split: {g: int(np.sum(groups[idx] == g)) for g in GROUPS}
        for split, idx in parts.items()
    }
    audit["split_counts"] = {key: len(value) for key, value in parts.items()}
    audit["split_overlap"] = 0
    for split, choices in (("train", ("M0",)), ("calibration", tuple(MIXTURES)), ("test", tuple(MIXTURES))):
        for mix in choices:
            for g in GROUPS:
                needed = round((train_n if split == "train" else sample_n) * MIXTURES[mix][g])
                available = audit["split_group_counts"][split][g]
                if available < needed:
                    raise ValueError(f"{split}/{mix}/{g}: benoetigt {needed}, verfuegbar {available}")

    attack_frame, attack_labels, thursday_benign_mask = None, None, None
    if thursday_csv is not None:
        thursday_csv = Path(thursday_csv)
        attack_df = pd.read_csv(thursday_csv, low_memory=False, encoding="utf-8-sig")
        attack_df.columns = attack_df.columns.str.strip()
        if "Label" not in attack_df:
            raise ValueError("Donnerstags-CSV ohne Label.")
        attack_labels = attack_df["Label"].astype(str).str.strip()
        thursday_benign_mask = attack_labels.str.casefold().eq("benign").to_numpy()
        if not set(feature_cols).issubset(attack_df.columns):
            missing = sorted(set(feature_cols) - set(attack_df.columns))
            raise ValueError(f"Donnerstags-CSV fehlen Modellfeatures: {missing}")
        attack_frame = attack_df[feature_cols].apply(pd.to_numeric, errors="coerce")
        attack_frame = attack_frame.replace([np.inf, -np.inf], np.nan).astype(np.float32)

    results, by_group, recall_rows, thursday_rows = [], [], [], []
    score_direction = "higher -score_samples = more anomalous; alarm iff score > threshold"
    for seed in range(seeds):
        rng = np.random.default_rng(1000 + seed)
        train_idx = mixture_indices(parts["train"], groups, "M0", train_n, rng)
        cal_idx = {mix: mixture_indices(parts["calibration"], groups, mix, sample_n, rng)
                   for mix in MIXTURES}
        test_idx = {mix: mixture_indices(parts["test"], groups, mix, sample_n, rng)
                    for mix in MIXTURES}
        imputer = SimpleImputer(strategy="median", keep_empty_features=True)
        x_train = imputer.fit_transform(X.iloc[train_idx])
        if not np.isfinite(x_train).all():
            raise ValueError("Nicht-endliche Trainingswerte nach Imputation.")
        model = IsolationForest(
            n_estimators=100, max_samples=256, contamination="auto",
            random_state=1000 + seed, n_jobs=-1,
        )
        model.fit(x_train)
        cal_scores = {mix: _convert_score(model, imputer, X, idx) for mix, idx in cal_idx.items()}
        test_scores = {mix: _convert_score(model, imputer, X, idx) for mix, idx in test_idx.items()}
        thursday_benign_scores = None
        if attack_frame is not None and thursday_benign_mask.any():
            thursday_benign_scores = anomaly_scores(
                model, imputer.transform(attack_frame.loc[thursday_benign_mask])
            )

        for alpha in (0.01, 0.05):
            calibrated = {mix: calibrate(scores, alpha) for mix, scores in cal_scores.items()}
            plans = [("Hauptversuch_M0_kalibriert", "M0", tm) for tm in MIXTURES]
            plans += [("Passend_rekalibriert", tm, tm) for tm in ("M1", "M2", "M3")]
            for experiment, cm, tm in plans:
                c = calibrated[cm]
                measured = evaluate(test_scores[tm], c)
                row = {
                    "seed": seed, "experiment": experiment,
                    "calibration_mix": cm, "test_mix": tm,
                    "target_fpr": alpha,
                    "calibration_fpr": c["calibration_fp"] / c["calibration_n"],
                    "calibration_fp": c["calibration_fp"],
                    "calibration_n": c["calibration_n"],
                    "threshold": c["threshold"],
                    "test_fpr": measured["fpr"], "fp": measured["fp"], "tn": measured["tn"],
                    "test_n": measured["n"], "delta_pp": measured["delta_pp"],
                    "delta_vs_calibration_pp": 100 * (measured["fpr"] - c["calibration_fp"] / c["calibration_n"]),
                    "fp_per_10000": measured["fpr"] * 10000,
                }
                results.append(row)
                for g in GROUPS:
                    mask = groups[test_idx[tm]] == g
                    sub_scores = test_scores[tm][mask]
                    group_fp = int(np.sum(sub_scores > c["threshold"]))
                    by_group.append({
                        "seed": seed, "experiment": experiment,
                        "calibration_mix": cm, "test_mix": tm, "target_fpr": alpha,
                        "group": g, "n": int(len(sub_scores)), "fp": group_fp,
                        "fpr": group_fp / len(sub_scores),
                    })

            if thursday_benign_scores is not None:
                extra = evaluate(thursday_benign_scores, calibrated["M0"])
                thursday_rows.append({
                    "seed": seed, "target_fpr": alpha,
                    "condition": "Thursday-Morning-WebAttacks CSV, BENIGN only",
                    "n": extra["n"], "fp": extra["fp"],
                    "fpr": extra["fpr"], "delta_pp": extra["delta_pp"],
                    "calibration_mix": "M0",
                })

            if attack_frame is not None:
                # Apply thresholds defined on benign calibration ONLY.
                for attack, fragments in ATTACKS.items():
                    mask = attack_labels.str.casefold().apply(
                        lambda s: any(fragment in s for fragment in fragments)
                    ).to_numpy()
                    n = int(mask.sum())
                    if not n:
                        recall_rows.append({
                            "seed": seed, "target_fpr": alpha, "attack": attack,
                            "n_attacks": 0, "detected": 0, "recall": np.nan,
                        })
                        continue
                    attack_score = anomaly_scores(model, imputer.transform(attack_frame.loc[mask]))
                    detected = int(np.sum(attack_score > calibrated["M0"]["threshold"]))
                    recall_rows.append({
                        "seed": seed, "target_fpr": alpha, "attack": attack,
                        "n_attacks": n, "detected": detected, "recall": detected / n,
                    })

    results_df = pd.DataFrame(results)
    results_df.to_csv(folder / "metrics.csv", index=False, float_format="%.10g")
    pd.DataFrame(by_group).to_csv(folder / "gruppen_fpr.csv", index=False, float_format="%.10g")
    summary = (results_df.groupby(["experiment", "calibration_mix", "test_mix", "target_fpr"])
               .agg(mean_fpr=("test_fpr", "mean"), std_fpr=("test_fpr", "std"),
                    min_fpr=("test_fpr", "min"), max_fpr=("test_fpr", "max"),
                    mean_delta_pp=("delta_pp", "mean"), n_seeds=("seed", "count"))
               .reset_index())
    summary.to_csv(folder / "zusammenfassung.csv", index=False, float_format="%.10g")
    if recall_rows:
        pd.DataFrame(recall_rows).to_csv(folder / "angriffe_recall.csv", index=False)
    if thursday_rows:
        pd.DataFrame(thursday_rows).to_csv(folder / "donnerstag_fpr.csv", index=False)

    manifest = {
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "monday_csv": str(monday_csv), "monday_sha256": sha256(monday_csv),
        "thursday_csv": str(thursday_csv) if thursday_csv else None,
        "thursday_sha256": sha256(thursday_csv) if thursday_csv else None,
        "dataset_version": "User-provided CIC-IDS2017 MachineLearningCSV; official checksum not yet verified",
        "split_method": "fixed stratified random flow-level split; 60/20/20 by port group",
        "split_seed": split_seed, "seeds": list(range(seeds)), "train_n": train_n,
        "calibration_n": sample_n, "test_n": sample_n, "target_fprs": [0.01, 0.05],
        "mixtures": MIXTURES, "training_mixture": "M0",
        "n_estimators": 100, "max_samples": 256, "contamination": "auto (not calibration)",
        "score_direction": score_direction, "calibration_ties": "strict score > threshold",
        "imputation": "training-only median; infinities to NaN; same fitted imputer for all other splits",
        "duplicates": "drop exact complete CSV rows before splitting",
        "feature_columns": feature_cols, "excluded_features": sorted(EXCLUDE),
        "audit": audit,
        "test_pool_overlap_between_mixtures":
            "possible; within each mixture no repeated flow; cross-mixture comparisons are paired/non-independent",
        "known_limitations": [
            "CSV lacks timestamps, Flow ID and IPs; session or chronological separation cannot be verified.",
            "Flow-level random split may share correlated sessions across train/calibration/test.",
            "Thursday attack labels and data quality have not been independently verified.",
            "Thursday extra FPR uses only Thursday morning BENIGN rows, not the whole Thursday.",
            "Cross-day duplicate flows have not yet been excluded; Thursday analysis is supplementary.",
            "No block bootstrap: cannot infer trustworthy time blocks from this CSV.",
            "No causal attribution solely from FPR shifts; port groups are only proxies.",
            "10-seed standard deviation reflects seeds, not independent dataset replications.",
            "Do not treat Wilson independent-flow confidence intervals as validated here.",
        ],
        "python": platform.python_version(), "pandas": pd.__version__,
        "numpy": np.__version__, "scikit_learn": sklearn.__version__,
        "runtime_seconds": round(time.time() - start, 2),
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (folder / "datenpruefung.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--monday", required=True, type=Path)
    parser.add_argument("--thursday", type=Path, default=None)
    parser.add_argument("--seeds", type=int, default=1)
    parser.add_argument("--train-n", type=int, default=100000)
    parser.add_argument("--sample-n", type=int, default=10000)
    parser.add_argument("--out", type=Path, default=Path("results/expose_runs"))
    args = parser.parse_args()
    folder = run_expose(args.monday, thursday_csv=args.thursday,
                        seeds=args.seeds, train_n=args.train_n,
                        sample_n=args.sample_n, out_root=args.out)
    print("Experiment abgeschlossen:", folder)
    print(pd.read_csv(folder / "zusammenfassung.csv").to_string(index=False))


if __name__ == "__main__":
    main()
