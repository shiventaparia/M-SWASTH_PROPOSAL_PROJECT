"""Fit an offline, protocol-specific research classifier. Never uploads data."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score, confusion_matrix, balanced_accuracy_score
from sklearn.preprocessing import StandardScaler

BANDS = ('0_3','3_6','6_10')
FOOT = [f'{stat}_{band}' for band in BANDS for stat in ('mean','difference')]
RELATIVE = ['share_'+b for b in BANDS]+['asymmetry_'+b for b in BANDS]
KNEE = ['excursion_deg','peak_relative_dps','five_cycles_s']
AUDIO = ['peak_hz','level_dbfs']
REF = '8f2f894fa0842bfec565782fa5d1235fb9a829ac'

def records(path, mode):
    seen=set()
    with path.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            if mode in ('feet','relative'):
                if row['cohort'] not in ('HS','KOA') or row['protocol']!='8.5m - uturn - 8.5m':
                    continue
                subject=row['subject_id']
                key=row['trial_id']
                target=int(row['cohort']=='KOA')
                values=[]
                for band in BANDS:
                    a,b=[float(row[f'{side}_li_mag_{band}']) for side in ('RF','LF')]
                    values.extend([(a+b)/2,abs(a-b)])
                if mode=='relative':
                    means=values[::2]
                    if min(means)<=0:
                        raise ValueError('Zero band intensity')
                    values=[v/sum(means) for v in means]+[v/m for v,m in zip(values[1::2],means)]
            else:
                subject=row['participant'].strip()
                target=int(row['label'])
                key=(path.parent/row['file']).resolve()
                if not key.is_relative_to(path.parent.resolve()) or key.suffix!='.json':
                    raise ValueError('Expected local feature JSON under the manifest directory')
                item=json.loads(key.read_text(encoding='utf8'))
                if item.get('protocol')!='hinge5-v1' or item.get('cycles')!=5 or item.get('source')!='ESP32 bench recording':
                    raise ValueError('Require five completed cycles and an original ESP32 feature export')
                values=[float(item[k]) for k in KNEE+(AUDIO if mode=='knee_audio' else [])]
            if key in seen or not subject or target not in (0,1) or not np.isfinite(values).all():
                raise ValueError('Duplicate recording, invalid label, ID or signal')
            seen.add(key)
            yield subject,target,values

def fit(data,mode):
    groups={}
    for s,y,v in data:
        if s in groups and groups[s][0]!=y:
            raise ValueError('Conflicting labels for participant')
        groups.setdefault(s,(y,[]))[1].append(v)
    # Split by person before fitting the scaler. Equal influence per person and class.
    ids=sorted(groups)
    labels=np.array([groups[s][0] for s in ids],int)
    counts=np.bincount(labels,minlength=2)
    if min(counts)<5:
        raise ValueError('Need at least five independent participants in each class to run this experiment')
    def model(indices):
        x=[];y=[];weights=[]
        totals=np.bincount(labels[indices])
        for i in indices:
            label,trials=groups[ids[i]]
            x.extend(trials);y.extend([label]*len(trials))
            weights.extend([len(indices)/(2*totals[label]*len(trials))]*len(trials))
        scale=StandardScaler().fit(x,sample_weight=weights)
        clf=LogisticRegression(C=0.25,max_iter=2000).fit(scale.transform(x),y,sample_weight=weights)
        return scale,clf,np.asarray(x)
    scores=np.zeros(len(ids))
    for tr,te in StratifiedKFold(5,shuffle=True,random_state=42).split(ids,labels):
        sc,clf,_=model(tr)
        for i in te:
            scores[i]=clf.decision_function(sc.transform(groups[ids[i]][1])).mean()
    tn,fp,fn,tp=confusion_matrix(labels,scores>=0).ravel()
    sc,clf,x=model(np.arange(len(ids)))
    summary=dict(people=len(ids),trials=len(x),controls=int(counts[0]),cases=int(counts[1]),
                 auc=float(roc_auc_score(labels,scores)),
                 balanced_accuracy=float(balanced_accuracy_score(labels,scores>=0)),
                 sensitivity=float(tp/(tp+fn)),specificity=float(tn/(tn+fp)),
                 tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp))
    return dict(schema=1,mode=mode,protocol='feet85-v1' if mode in ('feet','relative') else 'hinge5-v1',
                features=RELATIVE if mode=='relative' else FOOT if mode in ('feet','relative') else KNEE+(AUDIO if mode=='knee_audio' else []),
                source=REF if mode in ('feet','relative') else 'local research cohort',
                center=sc.mean_.tolist(),scale=sc.scale_.tolist(),coef=clf.coef_[0].tolist(),
                intercept=float(clf.intercept_[0]),low=x.min(0).tolist(),high=x.max(0).tolist(),
                evaluation=summary)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('feet','relative','knee','knee_audio'))
    parser.add_argument('data',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    model=fit(records(args.data,args.mode),args.mode)
    payload=json.dumps(model,indent=2,allow_nan=False)
    if args.mode in ('feet','relative'):
        if args.output.suffix!='.js':parser.error('Use a .js output for the bundled foot model')
        name='relativeModel' if args.mode=='relative' else 'gaitModel'
        payload='const '+name+' = '+payload+';\nif(typeof module!=="undefined") module.exports='+name+';'
    elif args.output.suffix!='.json':parser.error('Use a .json output for local knee models')
    args.output.write_text(payload+'\n',encoding='utf8')
    print(model['evaluation'])
