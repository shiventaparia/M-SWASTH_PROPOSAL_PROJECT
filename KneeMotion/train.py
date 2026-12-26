"""Fit an offline, protocol-specific research classifier. Never uploads data."""
import argparse
import csv
import json
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score, confusion_matrix, balanced_accuracy_score
from sklearn.preprocessing import StandardScaler

KNEE = ['excursion_deg','peak_relative_dps','five_cycles_s']
AUDIO = ['peak_hz','level_dbfs']
PROTOCOLS = ('hinge5-v1','hinge5-pca-v2')
PCA_VERSION = 'hinge-pca-2.0'

def _instant(value):
    date = datetime.fromisoformat(value.replace('Z','+00:00'))
    if date.tzinfo is None:
        raise ValueError('Timestamp needs a timezone')
    return date.astimezone(timezone.utc)

def validate_record(item, protocol):
    if protocol not in PROTOCOLS or item.get('protocol')!=protocol:
        raise ValueError('Recording protocol does not match selected training protocol')
    if item.get('cycles')!=5 or item.get('source')!='ESP32 bench recording':
        raise ValueError('Require five completed cycles and an original ESP32 feature export')
    p=item.get('provenance') or {}
    if not isinstance(p,dict): raise ValueError('Invalid recording provenance')
    if protocol=='hinge5-v1':
        if p and p.get('mode')!='fixed-y':
            raise ValueError('Fixed-Y protocol requires fixed-Y measurements')
        return  # Pre-provenance legacy fixed-Y exports remain supported.
    c=p.get('calibration') or {}
    try:
        valid=(p.get('mode')=='pca' and p.get('analysis_version')==PCA_VERSION
            and c.get('version')==PCA_VERSION and c.get('source')=='ESP32 bench recording'
            and isinstance(p.get('firmware'),str) and bool(p['firmware'])
            and c.get('firmware')==p['firmware'] and len(c.get('frames',[]))==2
            and _instant(c['recorded_at'])<=_instant(c['created_at'])<=_instant(p['recorded_at']))
    except (TypeError, ValueError, AttributeError, KeyError):
        valid=False
    if not valid:
        raise ValueError('PCA requires matching live calibration, firmware, analysis version and timestamps; recalibrate and record again')


def records(path, mode, protocol=PROTOCOLS[0]):
    if protocol not in PROTOCOLS: raise ValueError("Unsupported protocol")
    seen=set()
    with path.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            subject=row['participant'].strip()
            target=int(row['label'])
            key=(path.parent/row['file']).resolve()
            if not key.is_relative_to(path.parent.resolve()) or key.suffix!='.json':
                raise ValueError('Expected local feature JSON under the manifest directory')
            item=json.loads(key.read_text(encoding='utf8'))
            validate_record(item, protocol)
            values=[float(item[k]) for k in KNEE+(AUDIO if mode=='knee_audio' else [])]
            if key in seen or not subject or target not in (0,1) or not np.isfinite(values).all():
                raise ValueError('Duplicate recording, invalid label, ID or signal')
            seen.add(key)
            yield subject,target,values

def uncertainty(labels,scores,seed=42,repetitions=4000):
    # Stratified participant bootstrap of held-out scores, not trial bootstrap.
    # Conditional on these fitted CV models; does not include retraining uncertainty.
    rng=np.random.default_rng(seed)
    groups=[np.flatnonzero(labels==i) for i in (0,1)]
    estimates=[]
    for _ in range(repetitions):
        i=np.concatenate([rng.choice(g,len(g),replace=True) for g in groups])
        estimates.append((roc_auc_score(labels[i],scores[i]),
                          balanced_accuracy_score(labels[i],scores[i]>=0)))
    def wilson(success,total):
        z=1.95996398454; p=success/total; d=1+z*z/total
        center=(p+z*z/(2*total))/d
        radius=z*np.sqrt(p*(1-p)/total+z*z/(4*total*total))/d
        return [float(max(0,center-radius)),float(min(1,center+radius))]
    tn,fp,fn,tp=confusion_matrix(labels,scores>=0).ravel()
    bounds=np.percentile(estimates,[2.5,97.5],axis=0).T.tolist()
    return dict(level=.95,method='stratified participant bootstrap of fixed out-of-fold predictions; Wilson for sensitivity/specificity',
                repetitions=repetitions,seed=seed,auc=bounds[0],balanced_accuracy=bounds[1],
                sensitivity=wilson(tp,tp+fn),specificity=wilson(tn,tn+fp),
                limitation='Conditional on CV predictions; not independent external validation or refit uncertainty.')

def fit(data,mode,protocol=PROTOCOLS[0]):
    if protocol not in PROTOCOLS: raise ValueError("Unsupported protocol")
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
                 tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp),
                 confidence_intervals=uncertainty(labels,scores),
                 warning="Small independent cohorts yield unstable performance estimates; external validation required.")
    return dict(schema=1,mode=mode,protocol=protocol,
                **({'analysis_version':PCA_VERSION} if protocol==PROTOCOLS[1] else {}),
                features=KNEE+(AUDIO if mode=='knee_audio' else []),
                source='local research cohort',
                center=sc.mean_.tolist(),scale=sc.scale_.tolist(),coef=clf.coef_[0].tolist(),
                intercept=float(clf.intercept_[0]),low=x.min(0).tolist(),high=x.max(0).tolist(),
                evaluation=summary)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('knee','knee_audio'))
    parser.add_argument('data',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--protocol',choices=PROTOCOLS,default=PROTOCOLS[0],help='Select one protocol; mixed data are rejected')
    args=parser.parse_args()
    model=fit(records(args.data,args.mode,args.protocol),args.mode,args.protocol)
    payload=json.dumps(model,indent=2,allow_nan=False)
    if args.output.suffix!='.json':parser.error('Use a .json output for local knee models')
    args.output.write_text(payload+'\n',encoding='utf8')
    print(model['evaluation'])
