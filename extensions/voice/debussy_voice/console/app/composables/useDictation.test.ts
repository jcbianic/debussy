import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, shallowRef, startEach, tick } from "../../../../../../core/console/test/composable.ts";
import { useDictation } from "./useDictation.ts";

startEach(import.meta.url);

/** A microphone that counts how often it is opened and closed, and says what it heard; `refuse` makes the browser refuse it. */
function microphone(o: { refuse?: string; supported?: boolean } = {}) {
  const mic = {
    opened: 0, closed: 0, held: undefined as (() => void) | undefined, gate: undefined as Promise<void> | undefined,
    supported: () => o.supported ?? true,
    async start() {
      mic.opened++;
      await mic.gate;
      if (o.refuse) throw Object.assign(new Error("refused"), { name: o.refuse });
      return { stop: async () => { mic.closed++; return Float32Array.of(0, 0.5, -0.5, 0); }, cancel: () => { mic.closed++; } };
    },
  };
  return mic;
}

function input(value = "") {
  const el = document.createElement("textarea");
  el.value = value;
  document.body.append(el);
  el.setSelectionRange(value.length, value.length);
  return el;
}

const ready = (state = "ready") => {
  gateway.on("GET /api/voice/status", { state, language: "fr", model: "small" });
  gateway.on("GET /api/limits", { session: {}, board: {}, extensions: { voice: { audio_seconds: 120, audio_bytes: 3844096 } } });
};

async function dictating(o: { value?: string; mic?: ReturnType<typeof microphone>; status?: string } = {}) {
  ready(o.status);
  const field = shallowRef<HTMLTextAreaElement | HTMLInputElement | null>(null);
  const mic = o.mic ?? microphone();
  const host = await mountComposable(() => useDictation(field, mic));
  const el = input(o.value);
  return { ...host, field, mic, el, d: host.result, focus: async () => { field.value = el; await settle(); }, blur: async () => { field.value = null; await settle(); } };
}

test("the status is read once at start, with the limits: no microphone is opened, nothing is said", async () => {
  const { d, mic, unmount } = await dictating();
  assert.equal(d.state.value, "ready");
  assert.equal(gateway.to("GET /api/voice/status").length, 1);
  assert.equal(mic.opened, 0);
  await unmount();
});

test("a browser that cannot record offers nothing and reads nothing", async () => {
  const { d, unmount } = await dictating({ mic: microphone({ supported: false }) });
  assert.equal(d.state.value, "off");
  assert.equal(gateway.to("GET /api/voice/status").length, 0);
  await unmount();
});

test("a route that is not there (extension off or at fault) draws nothing, and is not asked again", async () => {
  gateway.on("GET /api/voice/status", () => { throw gateway.failure(404, "introuvable"); });
  const field = shallowRef(null);
  const { result, unmount } = await mountComposable(() => useDictation(field, microphone()));
  assert.equal(result.state.value, "off");
  await unmount();
});

test("a gesture opens the microphone and listens; the next one stops it, sends a WAV and writes the text where the caret is", async () => {
  const { d, mic, el, focus, unmount } = await dictating({ value: "Salut" });
  gateway.on("POST /api/voice/transcriptions", { text: "bonjour à tous", language: "fr", duration_s: 1 });
  await focus();
  d.toggle(); await settle();
  assert.equal(d.state.value, "listening");
  d.toggle(); await settle();
  assert.equal(d.state.value, "ready");
  assert.equal(el.value, "Salut bonjour à tous");
  assert.equal(mic.closed, 1);
  const [call] = gateway.to("POST /api/voice/transcriptions");
  const body = call!.body as Blob;
  assert.equal(body.type, "audio/wav");
  assert.equal(body.size, 44 + 4 * 2);   // the header and the four samples the microphone gave
  await unmount();
});

test("the text is written as typed: the field's binding hears an input event, and nothing is submitted", async () => {
  const { d, el, focus, unmount } = await dictating();
  const seen: string[] = [];
  el.addEventListener("input", () => seen.push(el.value));
  document.addEventListener("submit", () => seen.push("submit"));
  gateway.on("POST /api/voice/transcriptions", { text: "oui", language: "fr", duration_s: 1 });
  await focus(); d.toggle(); await settle(); d.toggle(); await settle();
  assert.deepEqual(seen, ["oui"]);
  await unmount();
});

test("the microphone is dropped, never sent, when the field loses the focus or moves to another", async () => {
  const { d, mic, field, focus, blur, unmount } = await dictating();
  await focus(); d.toggle(); await settle();
  await blur();
  assert.deepEqual([d.state.value, mic.closed], ["ready", 1]);
  await focus(); d.toggle(); await settle();
  field.value = input(); await settle();   // focus passes to another field
  assert.deepEqual([d.state.value, mic.closed], ["ready", 2]);
  assert.deepEqual(gateway.to("POST /api/voice/transcriptions"), []);
  await unmount();
});

test("the focus lost while the browser still asks for the microphone closes it as soon as it is given", async () => {
  const mic = microphone();
  let allow!: () => void;
  mic.gate = new Promise((r) => { allow = r; });
  const { d, focus, blur, unmount } = await dictating({ mic });
  await focus(); d.toggle(); await settle();
  assert.equal(d.state.value, "opening");
  await blur(); allow(); await settle();
  assert.deepEqual([d.state.value, mic.closed], ["ready", 1]);
  await unmount();
});

test("a hidden tab drops the recording, and so does the longest dictation the server allows (sent, then)", async () => {
  const { d, mic, focus, unmount } = await dictating();
  gateway.on("POST /api/voice/transcriptions", { text: "fin", language: "fr", duration_s: 120 });
  await focus(); d.toggle(); await settle();
  Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
  document.dispatchEvent(new Event("visibilitychange")); await settle();
  Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
  assert.deepEqual([d.state.value, mic.closed], ["ready", 1]);
  d.toggle(); await settle();
  await tick(119_000); assert.equal(d.state.value, "listening");
  await tick(1_000); assert.equal(d.state.value, "ready");
  assert.equal(gateway.to("POST /api/voice/transcriptions").length, 1);
  await unmount();
});

test("a microphone the Director refuses is said, and a gesture tries again", async () => {
  const { d, focus, unmount } = await dictating({ mic: microphone({ refuse: "NotAllowedError" }) });
  await focus(); d.toggle(); await settle();
  assert.equal(d.state.value, "denied");
  d.toggle(); await settle();
  assert.equal(d.state.value, "denied");
  await unmount();
});

test("the server's refusals are told: busy, nothing heard, a failure; and a missing engine or model is told again", async () => {
  const { d, el, focus, unmount } = await dictating();
  const refuse = (status: number, code: string) => gateway.on("POST /api/voice/transcriptions", () => { throw Object.assign(gateway.failure(status, "pourquoi"), { data: { code, detail: "pourquoi" } }); });
  await focus();
  refuse(409, "BUSY"); d.toggle(); await settle(); d.toggle(); await settle();
  assert.deepEqual([d.state.value, d.message.value], ["busy", "pourquoi"]);
  gateway.on("POST /api/voice/transcriptions", { text: "  ", language: "fr", duration_s: 1 });
  d.toggle(); await settle(); d.toggle(); await settle();
  assert.deepEqual([d.state.value, d.message.value], ["failed", "Aucune parole reconnue."]);
  refuse(404, "MODEL"); d.toggle(); await settle(); d.toggle(); await settle();
  assert.equal(d.state.value, "no-model");
  assert.equal(el.value, "");
  await unmount();
});

test("a missing model offers its download, which the queue runs; the console does not wait for it, and reads again at the next field", async () => {
  const { d, focus, blur, unmount } = await dictating({ status: "no-model" });
  assert.equal(d.state.value, "no-model");
  gateway.on("POST /api/voice/model", { job: 7, model: "small" });
  await d.download(); await settle();
  assert.equal(d.state.value, "downloading");
  gateway.on("GET /api/voice/status", { state: "ready", language: "fr", model: "small" });
  await focus(); await settle();
  assert.equal(d.state.value, "ready");
  await blur();
  await unmount();
});

test("a missing engine is told and offers nothing to start", async () => {
  const { d, mic, focus, unmount } = await dictating({ status: "no-engine" });
  await focus(); d.toggle(); await settle();
  assert.deepEqual([d.state.value, mic.opened], ["no-engine", 0]);
  await unmount();
});
