import { test } from "node:test";
import assert from "node:assert/strict";
import { VOICE_RATE, voiceMono, voiceWav } from "./voiceWav.ts";

const text = (b: Uint8Array, at: number, n: number) => String.fromCharCode(...b.slice(at, at + n));

test("the WAV says RIFF, PCM, mono, 16 kHz, 16 bits, and its sizes are the samples'", () => {
  const wav = voiceWav(new Float32Array(VOICE_RATE / 2));   // half a second
  const v = new DataView(wav.buffer);
  assert.deepEqual([text(wav, 0, 4), text(wav, 8, 4), text(wav, 12, 4), text(wav, 36, 4)], ["RIFF", "WAVE", "fmt ", "data"]);
  assert.deepEqual([v.getUint16(20, true), v.getUint16(22, true), v.getUint32(24, true), v.getUint16(34, true)], [1, 1, 16000, 16]);
  assert.equal(v.getUint32(28, true), 32000);   // bytes per second
  assert.equal(v.getUint32(40, true), 16000);   // the data: 8000 samples of two bytes
  assert.equal(v.getUint32(4, true), wav.length - 8);
  assert.equal(wav.length, 44 + 16000);   // the duration: its data over 32000 bytes a second is 0.5 s
});

test("a sample becomes a signed 16-bit integer, clipped at the ends", () => {
  const v = new DataView(voiceWav(Float32Array.of(0, 1, -1, 0.5, 2, -3)).buffer);
  assert.deepEqual([0, 1, 2, 3, 4, 5].map((i) => v.getInt16(44 + i * 2, true)), [0, 32767, -32768, 16383, 32767, -32768]);
});

test("no sample is a WAV with a header alone", () => assert.equal(voiceWav(new Float32Array(0)).length, 44));

test("channels are mixed into their mean; one channel is kept as it is", () => {
  const left = Float32Array.of(1, 0, -1), right = Float32Array.of(0, 0, 1);
  assert.deepEqual([...voiceMono([left, right])], [0.5, 0, 0]);
  assert.equal(voiceMono([left]), left);
  assert.equal(voiceMono([]).length, 0);
});
