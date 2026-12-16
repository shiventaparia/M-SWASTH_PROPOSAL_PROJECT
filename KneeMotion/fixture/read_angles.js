// Sample the existing dashboard's relative angle at bench hold windows.
"use strict";
const fs = require("node:fs");
const { analyze } = require("../analysis.js");

function readAngles(session, sign, starts) {
  if (sign !== 1 && sign !== -1) throw Error("Sign must be +1 or -1.");
  if (!Array.isArray(session.rows) || session.flags !== 8 ||
      !Array.isArray(session.pcm) || session.pcm.length !== 0 ||
      !session.rows.every(row => Array.isArray(row) && row.length === 14 && row.every(Number.isFinite))) {
    throw Error("Use a valid motion-only session JSON from the dashboard.");
  }
  if (starts.length !== 4 || starts.some((value, i) => !Number.isFinite(value) ||
      value < 2 || (i > 0 && value < starts[i - 1] + 1))) {
    throw Error("Enter four non-overlapping hold starts in order, in seconds from capture start.");
  }
  const result = analyze(session.rows, session.flags);
  if (result.issues.length) throw Error(result.issues.join("; "));
  return starts.map((start, i) => {
    if (result.t.at(-1) < start + 1 - 1e-6) throw Error("Hold window extends beyond the recording.");
    const values = result.angle.filter((_, j) => result.t[j] >= start && result.t[j] < start + 1)
      .map(value => sign * value).sort((a, b) => a - b);
    if (values.length < 90) throw Error("Hold window has too few frames.");
    const mid = Math.floor(values.length / 2);
    const median = values.length % 2 ? values[mid] : (values[mid - 1] + values[mid]) / 2;
    return { target_deg: [30, 60, 90, 0][i], start_s: start, samples: values.length,
      device_deg: median, device_span_deg: values.at(-1) - values[0] };
  });
}

if (require.main === module) {
  try {
    const [file, sign, ...starts] = process.argv.slice(2);
    if (!file) throw Error("Usage: node fixture/read_angles.js session.json -1 t30 t60 t90 t0");
    console.log(JSON.stringify(readAngles(JSON.parse(fs.readFileSync(file, "utf8")), Number(sign),
      starts.map(Number)), null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
module.exports = { readAngles };
