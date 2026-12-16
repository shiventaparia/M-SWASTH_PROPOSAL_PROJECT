import sys
sys.path.insert(0,'.')
import research as r
import numpy as np
rng=np.random.default_rng(0)
x=rng.normal(size=(80,5))
g=np.repeat(np.arange(1,41),2)
y=g%2
res=r.evaluate(x,y,g)
assert res['participants']==40 and len(res['fold_auc'])==4
assert len(res['mean_auc'])==4
try:
    y[0]=1-y[0]
    r.evaluate(x,y,g)
    raise AssertionError()
except ValueError:pass
print('Grouped ML smoke test and inconsistent-label rejection passed')
