"""Reproducible comparison using only the 8.5 m out-and-back protocol."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from train import BANDS

METHODS = ('original', 'speed_only', 'bands_speed', 'relative', 'rbf')
SEEDS = (42, *range(19))

def read(path,other=False):
    # Reserve all the people with a matched trial for the main evaluation.
    with open(path,encoding='utf-8-sig',newline='') as stream:
        matched={r['subject_id'] for r in csv.DictReader(stream) if r['protocol']=='8.5m - uturn - 8.5m'}
    people={}
    seen=set()
    with open(path,encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            group=row['cohort']
            if (group not in ('HS','KOA','HOA') or (other and (row['subject_id'] in matched or group=='HOA')) or (not other and row['protocol']!='8.5m - uturn - 8.5m')):
                continue
            pid=row['subject_id']
            if not pid or row['trial_id'] in seen or people.setdefault(pid,(group,[]))[0]!=group:
                raise ValueError('Duplicate trial, missing ID or inconsistent participant')
            seen.add(row['trial_id'])
            f=[]
            for band in BANDS:
                a,b=(float(row[f'{s}_li_mag_{band}']) for s in ['RF','LF'])
                f.extend([(a+b)/2,abs(a-b)])
            f.append(float(row['speed']))
            if not np.isfinite(f).all() or min(f[::2])<=0:
                raise ValueError('Invalid feature')
            people[pid][1].append(f)
    return [people[k] for k in sorted(people)]

def features(x,method):
    if method=='speed_only':
        return x[:,6:]
    if method=='bands_speed':
        return x
    if method=='relative':
        means=x[:,0:6:2]
        return np.c_[means/means.sum(axis=1,keepdims=True),x[:,1:6:2]/means]
    return x[:,:6]

def fit(rows,method):
    y=np.array([label=='KOA' for label,_ in rows],int)
    n=np.array([len(x) for _,x in rows])
    weights=np.repeat(len(rows)/(2*np.bincount(y)[y]*n),n)
    x=features(np.vstack([x for _,x in rows]),method)
    sc=StandardScaler().fit(x,sample_weight=weights)
    model=SVC(C=1,gamma='scale') if method=='rbf' else LogisticRegression(C=.25,max_iter=2000)
    model.fit(sc.transform(x),np.repeat(y,n),sample_weight=weights)
    def score(r):
        z=features(np.array(r[1]),method)
        ok=((z>=x.min(axis=0)) & (z<=x.max(axis=0))).all(axis=1)
        return model.decision_function(sc.transform(z)),ok
    return score

def summarise(y,scores):
    return np.array([roc_auc_score(y,scores),np.mean(scores[y]>=0),np.mean(scores[~y]<0)])

def evaluate(rows,method):
    people=[r for r in rows if r[0]!='HOA']
    hip=[r for r in rows if r[0]=='HOA']
    y=np.array([c=='KOA' for c,_ in people])
    if min(np.bincount(y.astype(int),minlength=2))<5 or not hip:
        raise ValueError('Expected KOA, HS and separate HOA groups')
    runs=[];coverage=[];answered=[];first=[]
    for seed in SEEDS:
        pred=np.zeros(len(people));first_trial=pred.copy();accepted=np.full(len(people),np.nan)
        kept=0
        for tr,te in StratifiedKFold(5,shuffle=True,random_state=seed).split(pred,y):
            score=fit([people[i] for i in tr],method)
            for i in te:
                margins,ok=score(people[i])
                pred[i]=margins.mean()
                first_trial[i]=margins[0]
                kept+=int(ok.sum())
                if ok.any():accepted[i]=margins[ok].mean()
        runs.append(summarise(y,pred))
        first.append(summarise(y,first_trial))
        coverage.append([kept,np.isfinite(accepted).sum()])
        valid=np.isfinite(accepted)
        if len(set(y[valid]))==2:
            answered.append(summarise(y[valid],accepted[valid]))
    fitted=fit(people,method)
    stress=[fitted(r) for r in hip]
    result=np.array(runs)
    return dict(auc_sensitivity_specificity=result.mean(0).round(4).tolist(),
                auc_min_max=[round(float(fn(result[:,0])),4) for fn in (min,max)],
                seed42=result[0].round(4).tolist(),
                first_trial_mean=np.mean(first,axis=0).round(4).tolist(),
                mean_trials_people_in_range=np.mean(coverage,axis=0).round(2).tolist(),
                in_range_mean=np.mean(answered,axis=0).round(4).tolist() if answered else None,
                hip_positive=sum(int(m.mean()>=0) for m,_ in stress),
                hip_in_range_positive=sum(int(m[ok].mean()>=0) for m,ok in stress if ok.any()),
                hip_with_usable_trials=sum(int(ok.any()) for _,ok in stress))
def nested(rows):
    # Select only inside outer training people. Never optimise on a held-out fold.
    people=[r for r in rows if r[0]!='HOA']
    y=np.array([c=='KOA' for c,_ in people])
    picks={m:0 for m in METHODS}
    runs=[]
    for seed in SEEDS:
        pred=np.zeros(len(y))
        for tr,te in StratifiedKFold(5,shuffle=True,random_state=seed).split(pred,y):
            folds=list(StratifiedKFold(3,shuffle=True,random_state=seed).split(tr,y[tr]))
            def criterion(method):
                val=np.zeros(len(tr))
                for a,b in folds:
                    classify=fit([people[i] for i in tr[a]],method)
                    for j in b:
                        val[j]=classify(people[tr[j]])[0].mean()
                return roc_auc_score(y[tr],val)
            selected=max(METHODS,key=criterion)
            picks[selected]+=1
            classify=fit([people[i] for i in tr],selected)
            for j in te:
                pred[j]=classify(people[j])[0].mean()
        runs.append(summarise(y,pred))
    return dict(selections=picks,mean_auc_sensitivity_specificity=np.mean(runs,axis=0).round(4).tolist())

def transfer(rows,other):
    out={}
    for method in ('original','relative'):
        score=fit([r for r in rows if r[0]!='HOA'],method)
        out[method]={}
        for label in ('HS','KOA'):
            trials=[score(r) for r in other if r[0]==label]
            out[method][label]=dict(total=len(trials),positive=sum(int(m.mean()>=0) for m,_ in trials),
                in_range=sum(int(ok.any()) for _,ok in trials),
                positive_in_range=sum(int(m[ok].mean()>=0) for m,ok in trials if ok.any()))
    return out

def run(rows,other):
    return {'counts':{label:[len([r for r in rows if r[0]==label]),sum(len(x) for c,x in rows if c==label)]
                      for label in ['HS','KOA','HOA']},
            'seeds':list(SEEDS),'nested':nested(rows),'transfer':transfer(rows,other),'methods':{m:evaluate(rows,m) for m in METHODS}}
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(read(args.data),read(args.data,True)),indent=2))
