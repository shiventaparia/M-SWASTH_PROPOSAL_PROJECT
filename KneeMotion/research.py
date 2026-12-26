"""Offline exploratory model comparison. Never emits individual disease scores."""
import argparse
import json
import csv
from pathlib import Path
import numpy as np
from sklearn.ensemble import IsolationForest, GradientBoostingClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import roc_auc_score
from train import PROTOCOLS, validate_record, KNEE

MOTION = KNEE
AUDIO = ['peak_hz', 'level_dbfs']

def evaluate(features, labels, groups, folds=4):
    # A single binary endpoint per participant, independently assigned.
    if not np.isfinite(features).all() or set(labels)!={0,1}:
        raise ValueError('Need finite features and independent 0/1 labels')
    for g in set(groups):
        if not g or len(set(labels[groups==g]))!=1:
            raise ValueError('Missing participant ID or inconsistent endpoint')
    if min(len(set(groups[labels==k])) for k in (0,1))<folds:
        raise ValueError('Too few participants per class for requested folds')
    cv=StratifiedGroupKFold(folds,shuffle=True,random_state=42)
    results=[]
    for train,test in cv.split(features,labels,groups):
        if len(set(labels[test]))<2 or len(set(labels[train]))<2:
            raise ValueError('A fold lacks both classes. Collect more data or reduce folds.')
        assert set(groups[test]).isdisjoint(groups[train])
        scores={}
        for count,name in [(3,'motion'),(5,'motion_audio')]:
            x=features[:,:count]
            # Baseline and supervised estimator are both fit inside each training fold.
            iso=IsolationForest(n_estimators=80,random_state=17)
            iso.fit(x[train[labels[train]==0]])
            gb=GradientBoostingClassifier(max_depth=2,n_estimators=40,random_state=17)
            gb.fit(x[train],labels[train])
            for key,pred in [('isolation',-iso.score_samples(x[test])),
                             ('boosting',gb.predict_proba(x[test])[:,1])]:
                # Give participants equal test weight despite repeated sessions.
                ids=groups[test]
                truth=[labels[test][ids==g][0] for g in np.unique(ids)]
                avg=[pred[ids==g].mean() for g in np.unique(ids)]
                scores[name+'_'+key]=float(roc_auc_score(truth,avg))
        results.append(scores)
    return {'participants':len(set(groups)), 'fold_auc':results,
            'mean_auc':{k:float(np.mean([r[k] for r in results])) for k in results[0]}}

def run(path,folds,protocol=PROTOCOLS[0]):
    with path.open(encoding='utf-8-sig',newline='') as f:
        lines=list(csv.DictReader(f))
    matrix=[];labels=[];groups=[];used=set()
    for line in lines:
        p=(path.parent/line['file']).resolve()
        if p in used or not p.is_relative_to(path.parent.resolve()) or p.suffix!='.json':
            raise ValueError('Use unique feature files in the manifest directory')
        used.add(p)
        data=json.loads(p.read_text(encoding='utf8'))
        validate_record(data,protocol)
        matrix.append([float(data[k]) for k in MOTION+AUDIO])
        labels.append(int(line['label']))
        groups.append(line['participant'].strip())
    return {'protocol':protocol, **evaluate(np.asarray(matrix),np.asarray(labels),np.asarray(groups),folds)}

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manifest',type=Path)
    cli.add_argument('--folds',type=int,default=4)
    cli.add_argument('--protocol',choices=PROTOCOLS,default=PROTOCOLS[0])
    args=cli.parse_args()
    print(json.dumps(run(args.manifest,args.folds,args.protocol),indent=2))
