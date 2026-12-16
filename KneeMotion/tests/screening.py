"""Cross-check browser feature extraction, device packet scales and fitted weights."""
import json
import struct
import binascii
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from scipy.signal import butter, filtfilt
sys.path.insert(0,'.')
import train

def node(script):
    return json.loads(subprocess.check_output(['node','-e',script]))

demo=node("console.log(JSON.stringify(require('./screening').footDemo().rows))")
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'packet.bin'
    with path.open('wb') as stream:
        for i,row in enumerate(demo):
            raw=[round(x*2048/9.80665) if j%6<3 else 0 for j,x in enumerate(row[2:])]
            payload=struct.pack('<4sIIH12h320x',b'KM2!',i,i*10000,40,*raw)
            stream.write(payload+struct.pack('<H',binascii.crc_hqx(payload,65535)))
    actual=node("""
      const d=new (require('./analysis').Decoder)(),s=require('./screening'),m=require('./gait-model');
      const rows=[];let flags=0;
      d.push(require('fs').readFileSync("""+json.dumps(str(path))+"""),(row,p,f)=>{rows.push(row);flags|=f});
      const f=s.feet(rows,flags).features;
      const assert=require('node:assert/strict');
      assert.throws(()=>s.feet(rows,8));assert.throws(()=>s.feet(rows,56));
      assert.throws(()=>s.infer(m,'hinge5-v1',f));
      assert.throws(()=>s.infer(m,'feet85-v1',{...f,mean_0_3:10000}));
      console.log(JSON.stringify([Object.values(f),s.infer(m,'feet85-v1',f)]))
    """)
    x=np.array(demo)[:,[4,10]]/9.80665
    x=np.abs(np.round(x*2048)/2048)
    x=filtfilt(*butter(2,20,fs=100),x,axis=0)
    n=2048
    weighted=np.abs(np.fft.rfft(x,n=n,axis=0))*2/n*np.fft.rfftfreq(n,0.01)[:,None]
    expected=[]
    for lo,hi in [(0,3),(3,6),(6,10)]:
        a,b=weighted[int(lo*n/100):int(hi*n/100)+1].sum(axis=0)
        expected.extend([(a+b)/2,abs(a-b)])
    np.testing.assert_allclose(actual[0],expected,atol=1e-10)
    m=node("console.log(JSON.stringify(require('./gait-model')))")
    margin=(np.array(expected)-m['center'])/m['scale']@m['coef']+m['intercept']
    np.testing.assert_allclose(margin,actual[1],atol=1e-10)
    relative=node("console.log(JSON.stringify(require('./relative-model')))")
    features=json.dumps(dict(zip(m['features'],actual[0])))
    relative_score=node("const s=require('./screening'),m=require('./relative-model');"
                        "console.log(JSON.stringify(s.infer(m,'feet85-v1',s.normaliseBands("+features+"))))")
    bands=np.array(expected)[::2]
    norm=np.r_[bands/bands.sum(),np.array(expected)[1::2]/bands]
    estimate=(norm-relative['center'])/relative['scale']@relative['coef']+relative['intercept']
    np.testing.assert_allclose(relative_score,estimate,atol=1e-10)
    print('Relative model parity passed',relative_score)
    print('2000 binary frames, DSP, mode rejection and margin passed',margin)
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
