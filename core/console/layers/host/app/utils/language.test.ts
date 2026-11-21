// What the Host brick's utils write, in the reader's language: French is the reference (host.test.ts), English is here. Each plural is
// tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { hostDetail, hostLevelWords, hostSeries, HOST_PERIODS, type HostView } from "./host.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

test("a machine's load counts its cores at 0, 1 and 2, and its decimals follow the language", () => {
  const view = (cores: number) => ({ cores, load: 1.5, cpu_wait: null }) as unknown as HostView;
  assert.deepEqual([0, 1, 2].map((n) => hostDetail(view(n), "cpu", en)), ["load 1.50 / 0 cores", "load 1.50 / 1 core", "load 1.50 / 2 cores"]);
  assert.deepEqual([0, 1, 2].map((n) => hostDetail(view(n), "cpu", fr)), ["charge 1,50 / 0 cœur", "charge 1,50 / 1 cœur", "charge 1,50 / 2 cœurs"]);
});

test("the levels, the periods and the series' names are said in English, and in French", () => {
  assert.equal(hostLevelWords("bad", en), "machine saturated");
  assert.equal(hostLevelWords("bad", fr), "machine saturée");
  assert.deepEqual(HOST_PERIODS.map((p) => en.label(p.label)), ["24 h", "7 d", "30 d"]);
  assert.deepEqual(HOST_PERIODS.map((p) => fr.label(p.label)), ["24 h", "7 j", "30 j"]);
  assert.deepEqual(hostSeries([], en).map((s) => s.label), ["CPU", "Memory", "Swap", "Disk"]);
  assert.deepEqual(hostSeries([], fr).map((s) => s.label), ["CPU", "Mémoire", "Swap", "Disque"]);
});
