import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, reset } from "../../../../../test/nuxt.ts";
import { BOARD, state } from "../../../test/fixtures.ts";
import ArmPullRegion from "./ArmPullRegion.vue";

const group = { id: "backend", label: "Remise backend", kind: "pulls", labels: ["remise:backend"], state: "open", assignee: "", milestone: "", status: "", repository: "acme/app", connected: false, criteria: "PR ouvertes avec remise:backend" };
const types = [
  { id: "std", label: "Standard", birth: "todo", artifacts: [], decisions: [], journal: [], handler: null },
  { id: "resume", label: "Reprise", birth: "doing", artifacts: [], decisions: [], journal: [], handler: null },
];
const DETAIL = { board: { ...BOARD, pulls: [group], types, states: [state("todo", null, "À faire"), state("doing", ["todo"], "En cours")] } };
const pull = (number: number, more = {}) => ({
  number, ref: `acme/app#${number}`, title: `PR ${number}`, url: `https://github.com/acme/app/pull/${number}`, body: `corps ${number}`, author: "lea", state: "open", draft: false,
  head: `branche-${number}`, base: "main", card: null, refusal: "", why: "", last_type: "", ...more,
});
const LIST = { board: "flux", group, repository: "acme/app", last_type: "resume", pulls: [pull(418), pull(409, { card: 312, refusal: "ARMED", why: "Déjà armée par la carte 312." })] };
const wait = async (until: () => boolean) => { for (let i = 0; i < 60 && !until(); i++) await new Promise((r) => setTimeout(r, 10)); };
const click = (el: Element | null) => (el as HTMLElement).click();

function serve() {
  reset();
  gateway.on("GET /api/boards/flux", DETAIL);
  gateway.on("GET /api/cards/board/flux/pulls", LIST);
  gateway.on("GET /api/cards/board/flux/pull", (c: { query?: Record<string, unknown> }) => {
    const n = Number(String(c.query?.address).replace(/\D/g, ""));
    return n === 409 ? LIST.pulls[1] : pull(n, { last_type: "resume" });
  });
}

test("442:C9 arms a pull request chosen in its group", async () => {
  serve();
  gateway.on("POST /api/cards/arm", { id: 451 });
  const { find, findAll, emitted } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  click(findAll("[data-test=board-pull-row]")[0]!);
  await wait(() => !!find("[data-test=board-pull-submit]"));
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/pull").map((c) => c.query), [{ address: "acme/app#418" }]);   // the list's row is read by its address
  assert.match(find("[data-test=board-pull-preview]")!.textContent!, /PR 418/);
  click(find("[data-test=board-pull-submit]"));
  await wait(() => !!emitted.armed);
  assert.deepEqual(gateway.to("POST /api/cards/arm").map((c) => c.body), [{ board: "flux", pull: "acme/app#418", type: "resume", brief: "" }]);
  assert.equal(emitted.armed!.length, 1);
});
