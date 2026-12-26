"""Render the stress report and figures from node tests/stress.js output.
Optional reporting dependency: matplotlib. No measured or patient data."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
matplotlib.rcParams['svg.fonttype']='none'
import matplotlib.pyplot as plt

LABELS={
    'stable_mount_control':('Stable mount (control)','Mount rotation (°)'),
    'stale_remount_cross_axis':('Cross-axis remount, stale calibration','Shin remount (°)'),
    'recalibrated_remount_control':('Remount, then recalibrate (control)','Shin remount (°)'),
    'stale_remount_hinge_axis':('Hinge-axis remount, stale calibration','Shin remount (°)'),
    'dynamic_slip_cross_axis':('Cross-axis slip during movement','Shin slip (°)'),
    'dynamic_slip_hinge_axis':('Hinge-axis slip during movement','Shin slip (°)'),
    'drift':('Gyro drift','Final bias (°/s)'),
    'noise':('Noise','Gyro amplitude (°/s)'),
    'impact':('Impact','Added acceleration (g)'),
    'drops':('Packet loss','Consecutive missing frames'),
    'speed':('Speed','Frequency multiplier'),
}
def draw(rows, factors, name, title):
    fig,axes=plt.subplots((len(factors)+2)//3,3,figsize=(12,3.7*((len(factors)+2)//3)),layout='constrained')
    for ax,factor in zip(axes.ravel(),factors):
        data=[r for r in rows if r['factor']==factor]
        xs=[r['level'] for r in data]
        ax.plot(xs,[r['mae'] if r['mae'] is not None else float('nan') for r in data], 'o-',color='#007d72',label='Accepted MAE')
        ax.plot(xs,[r['max_error'] if r['max_error'] is not None else float('nan') for r in data], 's--',color='#315e9f',label='Accepted max error',alpha=.85)
        for r in data:
            if r['accepted']<r['trials']:
                ax.scatter(r['level'],0,marker='x',color='#b13c33',s=60,zorder=5)
                ax.annotate(f"{r['accepted']}/{r['trials']}",(r['level'],0),xytext=(0,8),textcoords='offset points',ha='center',fontsize=8,color='#b13c33')
        title_,unit=LABELS[factor]
        ax.set(xlabel=unit,ylabel='Angle error (°)',title=title_)
        ax.grid(alpha=.18)
        ax.set_ylim(bottom=-.4)
        ax.legend(loc='upper left',fontsize=8)
    for ax in axes.ravel()[len(factors):]:
        ax.axis('off')
    fig.suptitle(title+'\nRed × = rejection (not zero error); 3 deterministic seeds per level. Synthetic only.',fontsize=14)
    fig.savefig(name)
    plt.close(fig)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results',type=Path)
    parser.add_argument('--out',type=Path,default=Path(__file__).parent)
    args=parser.parse_args()
    rows=json.loads(args.results.read_text())['results']
    args.out.mkdir(parents=True,exist_ok=True)
    factors=list(LABELS)
    draw(rows,factors[:6],args.out/'stress.svg','KneeMotion: stable mounting vs stale calibration and slippage')
    draw(rows,factors[6:],args.out/'stress-faults.svg','KneeMotion: other one-factor stress controls')
    header="""# Synthetic stress results — revised protocol

Reproduce from KneeMotion: `node tests/stress.js /tmp/stress.json`, then `python validation/render_stress.py /tmp/stress.json` (requires matplotlib).

**Correction:** The earlier 0–90° table was a coordinate-transform control, not remount tolerance. Calibration and measurement used the same fixed sensor rotations; PCA cancels those ideal rotations. It did not establish accuracy under slipping straps or stale calibration.

## Design
- Three deterministic mount/noise seeds per level. Separate calibration and measurement noise streams; independent 3-D rotation axes for each IMU. In the stable controls, the physical transform is intentionally shared across calibration and measurement.
- Use a locked rigid calibration swing (both sensors moving), followed by a different five-cycle measurement (thigh stationary, shin moving). For the remount/slip sweeps, the starting mounting is 30° and an added shin-only rotation is **not** included in calibration, except in the explicit recalibration control.
- Cross-axis rotation is about the sensor-mapped physical X axis; hinge-axis rotation is about the sensor-mapped physical Y axis. Dynamic slip is a smooth one-way half-second rotation mid-recording, including the corresponding relative gyro angular rate. True hinge motion is unchanged.
- Sign is fixed by the positive first calibration swing, not flipped after looking at the estimated curve. The simulation is ideal planar motion with simplified accelerometer gravity, noise and perturbations, not realistic full-body dynamics. No patient or hardware data.
- MAE averages over accepted trials; max error is the worst accepted sample. Rejections have no angle error reported. Cross marks represent rejections, not zero MAE. A low accepted error does not incorporate rejected trials.

![Stable mounting, remount and slip](stress.svg)

![Other one-factor stress controls](stress-faults.svg)

## Important findings
- Stable mounting up to 90° and explicitly recalibrated remounts retain low error **only in ideal coordinate-transform controls**.
- Stale cross-axis remount and dynamic cross-axis slip are distinct. Baseline/axis gates reject sufficiently large cross-axis remounts but smaller changes can pass.
- Static hinge-axis remount can be invisible to this relative-angle estimator because the starting angle is zeroed. Hinge-axis slip **during** measurement introduces substantial accepted error; gyro-axis energy does not distinguish actual hinge motion from sensor rotation about that same axis.
- Recalibrate on every refit, mechanically key/secure mounts, and independently check start/end reference poses. Do not infer automatic detection of strap slip. The existing thresholds and fixed-Y physical fixture acceptance limits are unchanged; these simulations expose weaknesses, not clinical limits.

| Factor | Level | Accepted | MAE (°) | Max error (°) | Rejection reason(s) |
|---|---:|---:|---:|---:|---|
"""
    table=[]
    for r in rows:
        values=[r['factor'],str(r['level']),f"{r['accepted']}/{r['trials']}",
            f"{r['mae']:.3f}" if r['mae'] is not None else '—',
            f"{r['max_error']:.3f}" if r['max_error'] is not None else '—',
            '; '.join(r['issues']) or '—']
        table.append('| '+' | '.join(values)+' |')
    (args.out/'stress-results.md').write_text(header+'\n'.join(table)+'\n',encoding='utf8')
if __name__=='__main__':
    main()
