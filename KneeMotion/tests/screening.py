"""Check both single-leg training modes and browser inference."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,'.')
import train

def node(script):
    return json.loads(subprocess.check_output(['node','-e',script]))

with tempfile.TemporaryDirectory() as tmp:
    for mode in ('knee','knee_audio'):
        manifest=Path(tmp)/'local.csv'
        lines=['file,participant,label']
        rng=np.random.default_rng(42)
        for i in range(30):
            # Synthetic stand-ins solely for exercising the local training data contract.
            f=dict(zip(train.KNEE+train.AUDIO,rng.normal([70,80,10,500,-40],[5,4,1,50,5])))
            f.update(protocol='hinge5-v1',source='ESP32 bench recording',cycles=5)
            (Path(tmp)/f'{i}.json').write_text(json.dumps(f))
            lines.append(f'{i}.json,s{i},{i%2}')
        manifest.write_text('\n'.join(lines))
        model=train.fit(train.records(manifest,mode),mode)
        assert model['evaluation']['people']==30
        score=node("const m="+json.dumps(model)+";console.log(JSON.stringify(require('./screening').infer(m,'hinge5-v1',Object.fromEntries(m.features.map((k,i)=>[k,m.center[i]])))))")
        assert abs(score-model['intercept'])<1e-8
        print(mode,'training and browser compatibility passed')
