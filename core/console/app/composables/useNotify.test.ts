import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, nuxt, startEach } from "../../test/composable.ts";
import { copyText, useNotify } from "./useNotify.ts";

startEach(import.meta.url);

const clipboard = (writeText: (t: string) => Promise<void>) => Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
const shown = () => nuxt.toasts.map(({ id: _, ...t }) => t);

test("633:C3 each form has its duration, colour and icon", async () => {
  const { result, unmount } = await mountComposable(() => useNotify());
  const action = { label: "Annuler" };
  result.said("Envoyé");
  result.said("Classée", { why: "au tri", action });
  result.held("Pas remise", "en pause");
  result.failed("Refusée", "trop tard");
  assert.deepEqual(shown(), [
    { title: "Envoyé", description: undefined, duration: 5000, actions: undefined },
    { title: "Classée", description: "au tri", duration: 10000, actions: [action] },
    { title: "Pas remise", description: "en pause", color: "warning", icon: "i-lucide-triangle-alert", duration: 10000 },
    { title: "Refusée", description: "trop tard", color: "error", icon: "i-lucide-circle-alert", duration: 10000 },
  ]);
  await unmount();
});

test("a toast replaces the one of its slot, whoever said it, and no other", async () => {
  const { result, unmount } = await mountComposable(() => [useNotify(), useNotify()] as const);
  result[0].said("autre");
  result[0].said("un", { slot: "s" });
  result[1].said("deux", { slot: "s" });
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.open !== false]), [["autre", true], ["un", false], ["deux", true]]);
  await unmount();
});

test("633:C6 a copy says « Copié » and shows a short text, not a long one nor one of several lines", async () => {
  const written: string[] = [];
  clipboard(async (t) => { written.push(t); });
  const { result, unmount } = await mountComposable(() => useNotify());
  await result.copy("k7m2qx");
  await result.copy("x".repeat(121));
  await result.copy("a\nb");
  assert.deepEqual(written, ["k7m2qx", "x".repeat(121), "a\nb"]);
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.description, t.duration]), [["Copié", "k7m2qx", 5000], ["Copié", undefined, 5000], ["Copié", undefined, 5000]]);
  assert.deepEqual(nuxt.toasts.map((t) => t.open !== false), [false, false, true], "a new copy takes the previous one off");
  await unmount();
});

test("633:C6 a copy that failed says so, as an error", async () => {
  clipboard(async () => { throw new Error("denied"); });
  const { result, unmount } = await mountComposable(() => useNotify());
  await result.copy("k7m2qx");
  assert.deepEqual(shown(), [{ title: "Copie impossible", description: "k7m2qx", color: "error", icon: "i-lucide-circle-alert", duration: 5000 }]);
  await unmount();
});

test("copyText says whether it was written", async () => {
  const written: string[] = [];
  assert.equal(await copyText("k7m2qx", async (t) => { written.push(t); }), true);
  assert.deepEqual(written, ["k7m2qx"]);
  assert.equal(await copyText("k7m2qx", async () => { throw new Error("denied"); }), false);
});
