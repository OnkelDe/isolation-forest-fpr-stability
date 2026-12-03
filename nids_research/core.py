"""Benign-only training, quantile threshold calibration and FPR metrics."""
import math
import numpy as np
from sklearn.ensemble import IsolationForest

def fit_forest(X, seed=42, n_estimators=150, max_samples=256):
    if len(X) < 10:
        raise ValueError("At least ten training flows required")
    model = IsolationForest(n_estimators=n_estimators, max_samples=min(max_samples, len(X)),
                            contamination="auto", random_state=seed, n_jobs=-1)
    model.fit(X)
    return model

def anomaly_scores(model, X):
    # Larger means more anomalous; contamination/offset_ is NOT calibration.
    return -model.score_samples(X)

def calibrate(scores, target_fpr):
    """Strict > threshold. Achievable exceedance <= target on calibration sample.

    k=floor(alpha*n) points can exceed threshold (ties may reduce count).
    For k=0 threshold=max; otherwise threshold=(k+1)th largest score.
    """
    a=np.asarray(scores, dtype=float)
    if len(a)==0 or not np.isfinite(a).all() or not 0 < target_fpr < 1:
        raise ValueError("Invalid calibration scores or target FPR")
    k=math.floor(target_fpr*len(a))
    threshold=float(np.sort(a)[len(a)-k-1])
    return {"threshold":threshold,"target_fpr":float(target_fpr),
            "calibration_n":len(a),"calibration_fp":int(np.sum(a>threshold)),
            "resolution":1/len(a),"tie_rule":"score > threshold"}

def wilson_interval(k,n,z=1.959963984540054):
    if n<=0: raise ValueError("Empty test sample")
    p=k/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return max(0,center-radius),min(1,center+radius)

def evaluate(scores, calibration):
    scores=np.asarray(scores,dtype=float)
    if not len(scores) or not np.isfinite(scores).all():raise ValueError("Invalid test scores")
    fp=int(np.sum(scores>calibration["threshold"]))
    lo,hi=wilson_interval(fp,len(scores))
    return {"n":len(scores),"fp":fp,"tn":len(scores)-fp,
            "fpr":fp/len(scores),"ci_low":lo,"ci_high":hi,
            "target_fpr":calibration["target_fpr"],
            "delta_pp":100*(fp/len(scores)-calibration["target_fpr"])}
