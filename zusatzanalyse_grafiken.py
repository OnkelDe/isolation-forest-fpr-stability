"""Post-hoc diagnostics: original model draws, natural mixture and Thursday AUC/AP."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score,average_precision_score,roc_curve,precision_recall_curve
from nids_research import expose_study as e
from nids_research.core import anomaly_scores,calibrate
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('--monday',type=Path,required=True);p.add_argument('--thursday',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
orig=json.loads((Path(__file__).parent/'manifests/thursday_original.json').read_text());assert e.sha256(a.monday)==orig['monday_sha256'] and e.sha256(a.thursday)==orig['thursday_sha256']
df,groups,_=e.load_monday(a.monday);parts=e.split_fixed(groups);X=e.feature_frame(df);pool=X.iloc[parts['train']];X=X[[c for c in X.columns if pool[c].notna().any()]];del df,pool
h=pd.util.hash_pandas_object(X,index=False).to_numpy();overlap=np.isin(h[parts['test']],h[parts['train']]);(a.out/'feature_audit.json').write_text(json.dumps({'rows':len(h),'redundant_hashes':len(h)-len(np.unique(h)),'test_pool_n':len(overlap),'test_pool_hash_in_train_pool':int(overlap.sum())},indent=2))
T=pd.read_csv(a.thursday,encoding='utf-8-sig',low_memory=False);T.columns=T.columns.str.strip();y=~T['Label'].astype(str).str.strip().str.casefold().eq('benign').to_numpy();assert y.sum()==2180;T=T[X.columns].apply(pd.to_numeric,errors='coerce').replace([np.inf,-np.inf],np.nan).astype(np.float32)
rows=[];m4=[];th=[];curves=[];prcurves=[]
for seed in range(10):
 rng=np.random.default_rng(1000+seed);ti=e.mixture_indices(parts['train'],groups,'M0',20000,rng);ci={mix:e.mixture_indices(parts['calibration'],groups,mix,5000,rng) for mix in e.MIXTURES};test={mix:e.mixture_indices(parts['test'],groups,mix,5000,rng) for mix in e.MIXTURES};imp=SimpleImputer(strategy='median',keep_empty_features=True);model=IsolationForest(n_estimators=100,max_samples=256,contamination='auto',random_state=1000+seed,n_jobs=-1).fit(imp.fit_transform(X.iloc[ti]));score=anomaly_scores(model,imp.transform(T));cs={mix:anomaly_scores(model,imp.transform(X.iloc[idx])) for mix,idx in ci.items()};rows.append({'seed':seed,'roc_auc':roc_auc_score(y,score),'average_precision':average_precision_score(y,score),'prevalence':float(y.mean())});fpr,tpr,_=roc_curve(y,score);curves.append((fpr,tpr));precision,recall,_=precision_recall_curve(y,score);prcurves.append((recall,precision))
 rr=np.random.default_rng(3000+seed);ix=np.concatenate([rr.choice(parts['test'][groups[parts['test']]==group],n,replace=False) for group,n in zip(e.GROUPS,[1790,2010,1200])]);s4=anomaly_scores(model,imp.transform(X.iloc[ix]));
 for alpha in [.01,.05]:
  for mix,cscore in cs.items():
   c=calibrate(cscore,alpha);pred=score>c['threshold'];th.append({'seed':seed,'target_fpr':alpha,'calibration_mix':mix,'threshold':c['threshold'],'fpr':float(pred[~y].mean()),'recall':float(pred[y].mean())});
   if mix=='M0':m4.append({'seed':seed,'target_fpr':alpha,'test_mix':'M4','fpr':float((s4>c['threshold']).mean()),'n':len(s4),'fp':int((s4>c['threshold']).sum())})
 print(seed,rows[-1],flush=True)
pd.DataFrame(rows).to_csv(a.out/'auc.csv',index=False);pd.DataFrame(th).to_csv(a.out/'donnerstag_rekalibrierung.csv',index=False);pd.DataFrame(m4).to_csv(a.out/'m4.csv',index=False)
for c,typ,xlab,ylab in [(curves,'roc','Fehlalarmrate (FPR)','Erkennungsrate (TPR)'),(prcurves,'pr','Erkennungsrate (Recall)','Präzision (Precision)')]:
 fig,ax=plt.subplots(figsize=(7,4.2));
 for i,(xx,yy) in enumerate(c):ax.plot(xx,yy,alpha=.45,color='C0',lw=.9,label='10 Seed-Läufe' if i==0 else None)
 ax.plot([0,1],[0,1] if typ=='roc' else [y.mean(),y.mean()],color='C1',ls='--',label='Zufallsreferenz');ax.set(xlim=(0,1),ylim=(0,1),xlabel=xlab,ylabel=ylab);ax.legend(loc='lower right' if typ=='roc' else 'upper right');fig.tight_layout();fig.savefig(a.out/(typ+'.png'),dpi=180);plt.close(fig)
