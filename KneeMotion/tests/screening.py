"""Exercise real Dashboard exports, the CLI trainer and matching dashboard model inference.
Generated stand-ins are process-local tests, not human or physical evidence."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,'.')
import train
import research

def node(script):
    return json.loads(subprocess.check_output(['node','-e',script]))

exports=json.loads(subprocess.check_output(['node','tests/protocol_dashboard.js','export']))
assert len(exports)==24
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for protocol in train.PROTOCOLS:
        subset=[f for f in exports if f['protocol']==protocol]
        manifest=root/(protocol+'.csv')
        lines=['file,participant,label']
        for i,f in enumerate(subset):
            name=f'{protocol}-{i}.json'
            (root/name).write_text(json.dumps(f))
            lines.append(f'{name},mock-{i},{i%2}')
        manifest.write_text('\n'.join(lines))
        # Verify protocol mixing is not silently filtered, including the CLI's default.
        other=next(x for x in exports if x['protocol']!=protocol)
        (root/'mixed.json').write_text(json.dumps(other))
        mixed=root/'mixed.csv'
        mixed.write_text(manifest.read_text()+'\nmixed.json,other,0')
        try:
            list(train.records(mixed,'knee',protocol))
            raise AssertionError('Mixed protocols accepted')
        except ValueError as error:
            assert 'protocol' in str(error)
        try:
            research.run(mixed,4,protocol)
            raise AssertionError('Exploratory comparison accepted mixed protocols')
        except ValueError as error:
            assert 'protocol' in str(error)
        for mode in ('knee','knee_audio'):
            out=root/f'{protocol}-{mode}.json'
            subprocess.run([sys.executable,'train.py',mode,str(manifest),str(out),'--protocol',protocol],check=True,stdout=subprocess.DEVNULL)
            model=json.loads(out.read_text())
            assert model['protocol']==protocol and model['evaluation']['people']==12
            score=node("const m="+json.dumps(model)+";console.log(JSON.stringify(require('./screening').infer(m,m.protocol,Object.fromEntries(m.features.map((k,i)=>[k,m.center[i]])))))")
            assert abs(score-model['intercept'])<1e-8
            subprocess.run(['node','tests/protocol_dashboard.js',str(out)],check=True)
        if protocol=='hinge5-pca-v2':
            bad=json.loads(json.dumps(subset[0]))
            bad['provenance']['calibration']['firmware']='different'
            try:
                train.validate_record(bad,protocol)
                raise AssertionError('Mismatched calibration firmware accepted')
            except ValueError as error:
                assert 'calibration' in str(error)
        print(protocol,'both training modes and dashboard compatibility passed')
# Old legacy fixed-Y JSON without provenance remains accepted.
train.validate_record({'source':'ESP32 bench recording','cycles':5,'protocol':'hinge5-v1'},'hinge5-v1')
