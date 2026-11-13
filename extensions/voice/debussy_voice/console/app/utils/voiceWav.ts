// What the console sends to Voice's route: a WAV, 16 kHz, mono, 16-bit PCM (ADR 0057, D4), built from samples already at that rate.
// Pure; tested by `pnpm test`.

export const VOICE_RATE = 16000;

/** The samples of any number of channels mixed into one (their mean). */
export function voiceMono(channels: readonly Float32Array[]): Float32Array {
  const [first] = channels;
  if (!first) return new Float32Array(0);
  if (channels.length === 1) return first;
  const out = new Float32Array(first.length);
  for (const channel of channels) for (let i = 0; i < out.length; i++) out[i]! += channel[i]! / channels.length;
  return out;
}

/** The WAV file of `samples` (floats in -1…1, at `VOICE_RATE`): a 44-byte header, then each sample as a signed 16-bit integer. */
export function voiceWav(samples: Float32Array): Uint8Array<ArrayBuffer> {
  const bytes = samples.length * 2;
  const out = new Uint8Array(44 + bytes);
  const view = new DataView(out.buffer);
  const text = (at: number, s: string) => { for (let i = 0; i < s.length; i++) view.setUint8(at + i, s.charCodeAt(i)); };
  text(0, "RIFF"); view.setUint32(4, 36 + bytes, true); text(8, "WAVE");
  text(12, "fmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);   // PCM, one channel
  view.setUint32(24, VOICE_RATE, true); view.setUint32(28, VOICE_RATE * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, "data"); view.setUint32(40, bytes, true);
  samples.forEach((s, i) => { const x = Math.max(-1, Math.min(1, s)); view.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true); });
  return out;
}
