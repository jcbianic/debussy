import { test } from "node:test";
import assert from "node:assert/strict";
import { createPcmStream, voiceFailure, wavRate, WAV_HEADER } from "./voice.ts";

function wav(rate: number, samples: number[]): Uint8Array {
  const out = new Uint8Array(WAV_HEADER + samples.length * 2);
  const v = new DataView(out.buffer);
  out.set([..."RIFF"].map((c) => c.charCodeAt(0)), 0); v.setUint32(4, 0xffffffff, true);
  out.set([..."WAVEfmt "].map((c) => c.charCodeAt(0)), 8); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  out.set([..."data"].map((c) => c.charCodeAt(0)), 36); v.setUint32(40, 0xffffffff, true);
  samples.forEach((s, i) => v.setInt16(WAV_HEADER + i * 2, s, true));
  return out;
}

test("la fréquence est lue dans l'en-tête, rien d'autre n'est un WAV", () => {
  assert.equal(wavRate(wav(22050, [])), 22050);
  assert.equal(wavRate(wav(44100, [1])), 44100);
  assert.equal(wavRate(new Uint8Array(44)), undefined);
  assert.equal(wavRate(wav(22050, []).slice(0, 43)), undefined);
  assert.equal(wavRate(wav(5, [])), undefined);
});

test("un flux coupé n'importe où rend les mêmes échantillons que d'un seul morceau", () => {
  const bytes = wav(22050, [0, 16384, -16384, 32767, -32768]);
  const whole = createPcmStream().push(bytes);
  assert.deepEqual([...whole].map((x) => Math.round(x * 32768)), [0, 16384, -16384, 32767, -32768]);
  for (const cut of [1, 20, 44, 45, 46, 51]) {
    const s = createPcmStream();
    const got = [...s.push(bytes.slice(0, cut)), ...s.push(bytes.slice(cut))];
    assert.deepEqual(got, [...whole], `coupé à ${cut}`);
    assert.equal(s.rate, 22050);
  }
});

test("un flux qui n'est pas un WAV est refusé, un octet seul attend le suivant", () => {
  assert.throws(() => createPcmStream().push(new Uint8Array(60)), /illisible/);
  const s = createPcmStream();
  s.push(wav(22050, []));
  assert.equal(s.push(new Uint8Array([1])).length, 0);
  assert.equal(s.push(new Uint8Array([0])).length, 1);
});

test("le message d'un refus : celui du cœur, sinon le statut", async () => {
  assert.equal(await voiceFailure({ status: 503, json: async () => ({ error: "pas installé" }) }), "pas installé");
  assert.equal(await voiceFailure({ status: 502, json: async () => { throw new Error("x"); } }), "voix indisponible (502)");
  assert.equal(await voiceFailure({ status: 500, json: async () => ({ error: "" }) }), "voix indisponible (500)");
});
