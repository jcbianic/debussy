// L'extension Voix, côté page : ce que la lecture à voix haute reçoit (un WAV en flux, 16 bits mono, tailles 0xFFFFFFFF : bin/voice) mis en
// échantillons jouables, sans rien attendre de la fin. Pur (aucun navigateur), testé.
export const WAV_HEADER = 44;

// La fréquence d'échantillonnage lue dans l'en-tête RIFF/WAVE (octets 24 à 27), undefined si ce n'est pas un WAV de bin/voice.
export function wavRate(head: Uint8Array): number | undefined {
  if (head.length < WAV_HEADER) return undefined;
  const tag = (at: number, s: string) => [...s].every((c, i) => head[at + i] === c.charCodeAt(0));
  if (!tag(0, "RIFF") || !tag(8, "WAVE") || !tag(36, "data")) return undefined;
  const rate = new DataView(head.buffer, head.byteOffset, head.byteLength).getUint32(24, true);
  return rate >= 8000 && rate <= 96000 ? rate : undefined;
}

// Les morceaux d'un flux coupés n'importe où (même au milieu d'un échantillon de 2 octets) : `push` rend les échantillons complets reçus,
// en flottants -1..1 ; `rate` est connue dès l'en-tête reçu en entier.
export function createPcmStream() {
  let pending = new Uint8Array(0);
  let rate: number | undefined;
  return {
    get rate() { return rate; },
    push(chunk: Uint8Array): Float32Array<ArrayBuffer> {
      const all = new Uint8Array(pending.length + chunk.length);
      all.set(pending); all.set(chunk, pending.length);
      let from = 0;
      if (rate === undefined) {
        if (all.length < WAV_HEADER) { pending = all; return new Float32Array(0); }
        rate = wavRate(all);
        if (rate === undefined) throw new Error("audio illisible");
        from = WAV_HEADER;
      }
      const whole = (all.length - from) & ~1;
      pending = all.slice(from + whole);
      const view = new DataView(all.buffer, all.byteOffset + from, whole);
      const out = new Float32Array(whole / 2);
      for (let i = 0; i < out.length; i++) out[i] = view.getInt16(i * 2, true) / 32768;
      return out;
    },
  };
}

// Le message d'un refus de la voix : le `{error}` du cœur s'il y est, sinon le statut.
export async function voiceFailure(response: { status: number; json(): Promise<unknown> }): Promise<string> {
  const body = (await response.json().catch(() => null)) as { error?: unknown } | null;
  return typeof body?.error === "string" && body.error ? body.error : `voix indisponible (${response.status})`;
}
