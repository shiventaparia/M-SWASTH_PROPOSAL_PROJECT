"use strict";
const assert = require("node:assert/strict");
const { readAngles } = require("../fixture/read_angles");
const rad = Math.PI / 180;
const rows = [];
const poses = [[3, 0, 30], [7, 30, 60], [11, 60, 90], [15, 90, 0]];
for (let i = 0; i <= 1800; i++) {
  const t = i / 100;
  let angle = 0, velocity = 0;
  for (const [start, from, to] of poses) {
    if (t >= start) {
      angle = from + (to - from) * Math.min(t - start, 1);
      velocity = t < start + 1 ? to - from : 0;
    }
  }
  rows.push([i, i * 10, 0, 0, 9.80665 + (i % 2) * .001, 0, 0, 0,
    9.80665 * Math.sin(angle * rad), 0, 9.80665 * Math.cos(angle * rad), 0, -velocity, 0]);
}
const session = { rows, flags: 8, pcm: [] };
const windows = [5, 9, 13, 17];
const holds = readAngles(session, -1, windows);
for (const hold of holds) {
  assert(Math.abs(hold.device_deg - hold.target_deg) < 0.3);
  assert.equal(hold.samples, 100);
}
assert.throws(() => readAngles({...session, flags: 24}, -1, windows));
assert.throws(() => readAngles(session, -1, [5, 5.5, 13, 17]));
assert.throws(() => readAngles(session, -1, [5, 9, 13, 17.5]));
console.log("Synthetic four-angle session, timing windows and flag rejection passed");
