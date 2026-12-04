// The e2e's runner: how many shards it runs, and the one JUnit file it leaves for `tools/report.py`.
import { test } from "node:test";
import assert from "node:assert/strict";
import { cpuStrain, mergeJunit, shardCount } from "./run.mjs";

test("the shards are the machine's cores, at most four, unless E2E_SHARDS says, which must be a whole number of 1 or more", () => {
  assert.equal(shardCount(undefined, 2), 2);
  assert.equal(shardCount(undefined, 16), 4);
  assert.equal(shardCount("", 1), 1);
  assert.equal(shardCount("6", 2), 6);
  for (const bad of ["0", "-1", "2.5", "deux"]) assert.throws(() => shardCount(bad, 4), /E2E_SHARDS/, bad);
});

const phase = (...cases) => `<?xml version="1.0" encoding="utf-8"?>\n<testsuites>\n${cases.join("\n")}\n\t<!-- tests ${cases.length} -->\n\t<!-- duration_ms 12.5 -->\n</testsuites>\n`;

test("the phases' JUnit files are one, their cases in order, a failure with its own; their counts left out, a missing phase adding nothing", () => {
  const failed = '\t<testcase name="b" time="2" classname="test">\n\t\t<failure message="x">boom</failure>\n\t</testcase>';
  const merged = mergeJunit([phase('\t<testcase name="a" time="1" classname="test"/>', failed), phase('\t<testcase name="c" time="3" classname="test"/>'), ""]);
  assert.equal(merged, `<?xml version="1.0" encoding="utf-8"?>\n<testsuites>\n\t<testcase name="a" time="1" classname="test"/>\n${failed}\n\t<testcase name="c" time="3" classname="test"/>\n</testsuites>\n`);
  assert.equal(mergeJunit([]), '<?xml version="1.0" encoding="utf-8"?>\n<testsuites>\n\n</testsuites>\n');
});

test("a failure's colours are dropped: the merged file is XML a parser reads, its text kept", () => {
  const coloured = '\t<testcase name="a" time="1" classname="test" failure="Timeout.\x1b[2m  - waiting\x1b[22m"/>';
  const merged = mergeJunit([phase(coloured)]);
  assert.ok(merged.includes('failure="Timeout.[2m  - waiting[22m"'), merged);
  assert.ok(!merged.includes("\x1b"));
});

test("the CPU's strain is the higher of the load per core and the pressure's avg60, as the Host brick reads it", () => {
  const psi = "some avg10=12.00 avg60=63.50 avg300=20.00 total=1\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=0\n";
  assert.equal(cpuStrain(2, 4), 50);
  assert.equal(cpuStrain(1, 4, psi), 63.5);
  assert.equal(cpuStrain(4, 4, psi), 100);
  assert.equal(cpuStrain(0.4, 4, ""), 10);
});
