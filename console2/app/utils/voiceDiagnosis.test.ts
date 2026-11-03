import { test } from "node:test";
import assert from "node:assert/strict";
import { voiceDiagnosis, SETUP_LOG } from "./voiceDiagnosis.ts";
import { MAIL_TEXT_MAX } from "../../contract-guildery/releases.ts";
import type { VoiceExtView } from "../../contract-guildery/extensions.ts";

const failed: VoiceExtView = { dir: "/g/runtime/voice", dictation: false, reading: false, gpu: "pas de GPU NVIDIA (nvidia-smi absent)", setup: { state: "failed", tail: ["error: Failed to build `nvidia-cublas-cu12`", "voice-setup: exit 1"] } };

test("le message dit ce que la page sait : l'état, le GPU, le dossier, l'échec et sa sortie", () => {
  const t = voiceDiagnosis(failed);
  for (const part of ["Dictée : non installée", "Lecture à voix haute : non installée", "GPU : pas de GPU NVIDIA", "/g/runtime/voice", "Installation : en échec",
    "Failed to build `nvidia-cublas-cu12`", "voice-setup: exit 1", SETUP_LOG]) assert.ok(t.includes(part), part);
});

test("il demande un diagnostic sans installation, et nomme les deux sorties permises", () => {
  const t = voiceDiagnosis(failed);
  assert.match(t, /sans rien installer toi-même/);
  assert.match(t, /carte d'auto-amélioration/);
  assert.match(t, /commandes exactes/);
});

test("sans sortie d'installation, pas de bloc de code ; bin/voice muet est dit", () => {
  const t = voiceDiagnosis({ ...failed, gpu: "", error: "voice: cassé", setup: { state: "idle", tail: [] } });
  assert.ok(!t.includes("```") && t.includes("GPU : libre") && t.includes("jamais lancée") && t.includes("bin/voice ne répond pas : voice: cassé"));
});

test("une sortie très longue est rognée par le début : le message tient, la demande reste", () => {
  const long = Array.from({ length: 400 }, (_, i) => `ligne ${i} ${"x".repeat(40)}`);
  const t = voiceDiagnosis({ ...failed, setup: { state: "failed", tail: [...long, "voice-setup: exit 1"] } });
  assert.ok(t.length <= MAIL_TEXT_MAX, String(t.length));
  assert.ok(t.includes("voice-setup: exit 1") && t.includes("4. Dis-moi quoi vérifier") && !t.includes("ligne 0 "));
});
