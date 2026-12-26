const assert=require('node:assert/strict'),{metrics}=require('../validate_mocap');
assert.equal(metrics([-1,1]).mae_deg,1);
assert.equal(metrics([-1,1]).bias_deg,0);
assert(Math.abs(metrics([-1,1]).loa_deg[1]-1.96*Math.sqrt(2))<1e-9);
assert.equal(metrics([]),null);
console.log('Mocap metric arithmetic passed (synthetic only)');
