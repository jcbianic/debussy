// La présence du Directeur (SUP-4) : un battement {route, active} seulement si la page est visible ET qu'une saisie a eu lieu dans les 120 s ;
// un seul {active: false} quand la page se cache ; rien du tout quand l'appareil s'en est retiré. Jamais de texte, ni de coordonnées.
import assert from "node:assert/strict";
import test from "node:test";
import { BEAT_MS, IDLE_MS, createPresence, routeKind, type Beat } from "./usePresence.ts";

function setup(opts: { on?: boolean; status?: number } = {}) {
  const sent: Beat[] = [];
  const env = { t: 1_000_000, visible: true, on: opts.on ?? true, route: "board-kind" };
  const p = createPresence({
    now: () => env.t,
    visible: () => env.visible,
    enabled: () => env.on,
    route: () => env.route,
    send: async (b) => { sent.push(b); return opts.status ?? 204; },
  });
  const advance = async (ms: number) => { env.t += ms; await p.tick(); };
  return { p, env, sent, advance };
}

test("une saisie sur une page visible : un battement tout de suite, puis un par minute tant que la saisie a moins de 120 s", async () => {
  const { p, sent, advance } = setup();
  await p.input();
  assert.deepEqual(sent, [{ route: "board-kind", active: true }]);
  await p.input();   // une rafale de saisies ne fait pas une rafale de battements
  await advance(BEAT_MS);
  await advance(BEAT_MS);
  assert.equal(sent.length, 3);
  await advance(BEAT_MS);   // 180 s sans saisie : plus rien
  await advance(BEAT_MS);
  assert.equal(sent.length, 3);
});

test("sans aucune saisie, la page ouverte et visible ne bat jamais", async () => {
  const { sent, advance } = setup();
  for (let i = 0; i < 5; i++) await advance(BEAT_MS);
  assert.deepEqual(sent, []);
});

test("inactif depuis plus de 120 s : aucun battement, jusqu'à la saisie suivante", async () => {
  const { p, sent, advance, env } = setup();
  await p.input();
  await advance(IDLE_MS + 1);
  await advance(BEAT_MS);
  assert.equal(sent.length, 1);
  env.t += 1;
  await p.input();
  assert.equal(sent.length, 2);
});

test("page cachée : un seul {active: false}, puis aucun battement, même avec des saisies", async () => {
  const { p, env, sent, advance } = setup();
  await p.input();
  env.visible = false;
  await p.visibility();
  await p.visibility();
  assert.deepEqual(sent.at(-1), { route: "board-kind", active: false });
  assert.equal(sent.length, 2);
  await p.input();
  await advance(BEAT_MS);
  await advance(BEAT_MS);
  assert.equal(sent.length, 2);
  env.visible = true;   // de retour : rien tant qu'il ne touche à rien
  await p.visibility();
  await advance(BEAT_MS);
  assert.equal(sent.length, 2);
});

test("une page cachée sans battement actif avant ne dit rien", async () => {
  const { p, env, sent } = setup();
  env.visible = false;
  await p.visibility();
  assert.deepEqual(sent, []);
});

test("l'appareil retiré (préférence) n'envoie rien : ni battement, ni fin de plage", async () => {
  const { p, env, sent, advance } = setup({ on: false });
  await p.input();
  await advance(BEAT_MS);
  env.visible = false;
  await p.visibility();
  assert.deepEqual(sent, []);
});

test("retiré en cours de route : plus rien dès ce moment", async () => {
  const { p, env, sent, advance } = setup();
  await p.input();
  env.on = false;
  await p.input();
  await advance(BEAT_MS);
  env.visible = false;
  await p.visibility();
  assert.equal(sent.length, 1);
});

test("un cœur qui ne sert pas la présence (404, 501) : la console cesse d'essayer", async () => {
  const { p, sent, advance } = setup({ status: 404 });
  await p.input();
  await advance(BEAT_MS);
  await p.input();
  assert.equal(sent.length, 1);
});

test("le battement ne porte que la route et le drapeau ; la route est un nom, jamais un chemin ni un texte", async () => {
  const { p, sent } = setup();
  await p.input();
  assert.deepEqual(Object.keys(sent[0]!).sort(), ["active", "route"]);
  assert.equal(routeKind("board-tasks-id"), "board-tasks-id");
  assert.equal(routeKind("Instance Quota"), "instance-quota");
  assert.equal(routeKind(undefined), "page");
  assert.equal(routeKind(Symbol("x")), "page");
  assert.equal(routeKind("x".repeat(80)).length, 60);
});
