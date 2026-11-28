"""M0/M4 reproduction and forecast decomposition against the fixed test pool."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.ensemble import IsolationForest
from nids_research import expose_study as e
from nids_research.core import anomaly_scores,calibrate
p=argparse.ArgumentParser();p.add_argument('--monday',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
root=Path(__file__).parent; manifest=json.loads((root/'manifests/monday_original.json').read_text());assert e.sha256(a.monday)==manifest['monday_sha256']
old=pd.read_csv(root/'zusatzanalyse/m4.csv'); run=next((root/'results/expose_runs').iterdir()); ref=pd.read_csv(run/'gruppen_fpr.csv');ref=ref[(ref.test_mix=='M0')&(ref.calibration_mix=='M0')];metrics=pd.read_csv(run/'metrics.csv');metrics=metrics[(metrics.test_mix=='M0')&(metrics.calibration_mix=='M0')]
df,groups,_=e.load_monday(a.monday);parts=e.split_fixed(groups);X=e.feature_frame(df);trainpool=X.iloc[parts['train']];X=X[[c for c in X.columns if trainpool[c].notna().any()]];del df,trainpool
pool=parts['test']; pg=groups[pool]; weights=dict(zip(e.GROUPS,[.358,.402,.240])); sizes=dict(zip(e.GROUPS,[1790,2010,1200])); rows=[]
for seed in range(10):
 rng=np.random.default_rng(1000+seed);ti=e.mixture_indices(parts['train'],groups,'M0',20000,rng);ci={m:e.mixture_indices(parts['calibration'],groups,m,5000,rng) for m in e.MIXTURES};test={m:e.mixture_indices(pool,groups,m,5000,rng) for m in e.MIXTURES}; rr=np.random.default_rng(3000+seed); ix=np.concatenate([rr.choice(pool[pg==g],sizes[g],replace=False) for g in e.GROUPS]); imp=SimpleImputer(strategy='median',keep_empty_features=True);model=IsolationForest(n_estimators=100,max_samples=256,contamination='auto',random_state=1000+seed,n_jobs=-1).fit(imp.fit_transform(X.iloc[ti]));cs=anomaly_scores(model,imp.transform(X.iloc[ci['M0']]));ps=anomaly_scores(model,imp.transform(X.iloc[pool]));s0=ps[np.searchsorted(pool,test['M0'])];s4=ps[np.searchsorted(pool,ix)]
 for alpha in [.01,.05]:
  t=calibrate(cs,alpha)['threshold']; q=metrics[(metrics.seed==seed)&(metrics.target_fpr==alpha)].iloc[0];assert abs(t-q.threshold)<1e-9; assert (s4>t).sum()==old[(old.seed==seed)&(old.target_fpr==alpha)].fp.iloc[0];assert (s0>t).sum()==q.fp
  for g in e.GROUPS:
   z0=s0[groups[test['M0']]==g];z4=s4[groups[ix]==g];zp=ps[pg==g];fp0=int((z0>t).sum());fp4=int((z4>t).sum());fpp=int((zp>t).sum());qg=ref[(ref.seed==seed)&(ref.target_fpr==alpha)&(ref.group==g)].iloc[0];assert fp0==qg.fp and len(z0)==qg.n; w=weights[g];r0=100*fp0/len(z0);r4=100*fp4/len(z4);rp=100*fpp/len(zp);rows.append(dict(seed=seed,target_fpr=alpha,group=g,weight=w,n0=len(z0),fp0=fp0,n4=len(z4),fp4=fp4,n_pool=len(zp),fp_pool=fpp,overlap_n=len(np.intersect1d(test['M0'][groups[test['M0']]==g],ix[groups[ix]==g])),m0_rate_pp=r0,m4_rate_pp=r4,pool_rate_pp=rp,pred_pp=w*r0,observed_pp=w*r4,pool_pp=w*rp,delta_pp=w*(r4-r0),m0_sampling_pp=w*(r0-rp),m4_sampling_pp=w*(r4-rp)))
 print('seed',seed,'validated',flush=True)
d=pd.DataFrame(rows); d.to_csv(a.out/'m4_gruppen_je_seed.csv',index=False);cols=['pred_pp','observed_pp','pool_pp','delta_pp','m0_sampling_pp','m4_sampling_pp'];s=d.groupby(['seed','target_fpr'])[cols].sum().reset_index();s.to_csv(a.out/'m4_je_seed.csv',index=False);d.groupby(['target_fpr','group'])[cols+['m0_rate_pp','m4_rate_pp','pool_rate_pp']].mean().to_csv(a.out/'m4_gruppen_mittel.csv');s.groupby('target_fpr')[cols].agg(['mean','std','min','max']).to_csv(a.out/'m4_gesamt.csv');print(s.to_string(index=False));print(s.groupby('target_fpr')[cols].mean())
