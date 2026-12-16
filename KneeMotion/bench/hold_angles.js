"use strict";
const fs = require("node:fs");
const { Decoder } = require("../analysis.js");
const { readAngles } = require("../fixture/read_angles.js");

try {
  const decoder = new Decoder(), rows = [];
  let args = process.argv.slice(2);
  let frames;
  if (args[0] === "--motion") {
    const evidence = fs.readFileSync(args[1]);
    const end = evidence.indexOf("\r\n");
    if (end < 0 || !/^KM_FW [!-~]{1,80}$/.test(evidence.subarray(0, end).toString("ascii"))) {
      throw Error("Expected a retained bench motion capture.");
    }
    frames = evidence.subarray(end + 2);
    args = args.slice(2);
  } else {
    frames = fs.readFileSync(0);
  }
  decoder.push(frames, (row, pcm, flags) => {
    if (flags !== 8 || pcm.some(Boolean)) throw Error("Expected motion-only KM2 frames.");
    rows.push(row);
  });
  if (decoder.bad || decoder.buf.length) throw Error("Damaged hold capture.");
  const [sign, ...starts] = args.map(Number);
  process.stdout.write(JSON.stringify(readAngles({ rows, flags: 8, pcm: [] }, sign, starts)));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
