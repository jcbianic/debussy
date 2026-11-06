import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardRole, BoardRoleField, RoleField, RolesBoardView, RolesView, RoleView } from "../../contract-guildery/roles.ts";
import { boardSummary, notWiredNote, roleDetail, roleTiers, settingsTab, soonFor, stateGlyph } from "./roles.ts";

// Un fixture écrit à la main, à la forme de GET /api/roles : jamais recalculé par le code qu'il éprouve.
const fld = <V>(value: V, source = "operating/model-policy.json", applied = true): RoleField<V> => ({ value, source, applied });
const inh = <V>(f: RoleField<V>): BoardRoleField<V> => ({ ...f, state: "inherit" });
const over = <V>(value: V, file: string, applied = true): BoardRoleField<V> => ({ value, source: `surchargé · ${file}`, state: "over", applied });
const gone: BoardRoleField<null> = { value: null, source: "sans objet", state: "na", applied: false };

function role(key: string, dept: string | null, model: string, o: { enabled?: boolean; budget?: number; extra?: Partial<RoleView["template"]> } = {}): RoleView {
  const template = {
    model: fld(model), modelId: `claude-${model}-5`, effort: fld("high"), budget: fld(o.budget ?? 5, "guildery.conf SESSION_BUDGET_USD"), alert: null, total: null,
    skill: fld(null, "aucun skill", false), enabled: fld(o.enabled ?? true, "défaut : aucune clé enabled"), ...o.extra,
  };
  const same = (state: BoardRole["state"]): BoardRole => ({ state, model: inh(template.model), effort: inh(template.effort), budget: inh(template.budget), skill: inh(template.skill), enabled: inh(template.enabled) });
  return { key, dept, session: true, template, boards: { self: same(template.enabled.value ? "inherit" : "offInh"), tempo: same(template.enabled.value ? "inherit" : "offInh"), data: same(template.enabled.value ? "inherit" : "offInh"), broken: same("inherit") } };
}

const build = role("build", "tech", "default", { budget: 30, extra: { alert: fld(10, "guildery.conf BUILD_ALERT_USD") } });
build.boards.data = {
  state: "off", model: gone, effort: gone, budget: gone, skill: gone, enabled: { value: false, source: "surchargé · contexts/data.json", state: "over", applied: true },
};
const review = role("review", "qa", "default");
review.boards.data = { ...review.boards.data!, state: "over", model: over("scout", "contexts/data.json", false), skill: over("tdd", "contexts/data.json", false) };
review.boards.tempo = { ...review.boards.tempo!, state: "over", effort: over("low", "contexts/tempo.json", false) };
review.boards.broken = { ...review.boards.broken!, state: "over", model: over("scout", "contexts/broken.json") };   // un board en faute : le cœur n'aurait rien surchargé, le modèle de vue ne s'y fie pas
const grill = role("grill", "product", "slow");
const shaper = role("shaper", null, "slow", { enabled: false });
shaper.boards.data = { ...shaper.boards.data!, state: "re", enabled: { value: true, source: "surchargé · contexts/data.json", state: "over", applied: true } };
const card = role("card", null, "default", { budget: 20, extra: { total: fld(60, "guildery.conf CARD_BUDGET_USD") } });

const board = (id: string, label: string, o: Partial<RolesBoardView> = {}): RolesBoardView =>
  ({ id, label, wired: true, why: null, status: null, file: "", faults: [], summary: { fields: 0, disabled: 0, reenabled: 0 }, ...o });

const view: RolesView = {
  rev: "r1", at: "2026-11-06T10:00:00Z", permission: "bypassPermissions",
  models: [{ key: "scout", id: "claude-scout-5" }, { key: "default", id: "claude-default-5" }, { key: "slow", id: "claude-slow-5" }],
  skills: ["tdd"],
  boards: [
    board("self", "Self"),
    board("tempo", "Tempo", { wired: false, why: "aucun lancement ne passe encore ce board", status: "declared-not-wired", file: "contexts/tempo.json", summary: { fields: 1, disabled: 0, reenabled: 0 } }),
    board("data", "Data", { wired: false, why: "aucun lancement ne passe encore ce board", status: "declared-not-wired", file: "contexts/data.json", summary: { fields: 2, disabled: 1, reenabled: 1 } }),
    board("broken", "Broken", { file: "contexts/broken.json", faults: ["contexts/broken.json: an object expected"], summary: { fields: 3, disabled: 1, reenabled: 0 } }),
  ],
  roles: [build, review, grill, shaper, card],
};
const data = view.boards[2]!;

test("un glyphe par état : = hérité, ● surchargé, ⌀ désactivé (ici ou par le template), ↺ réactivé", () => {
  assert.deepEqual((["inherit", "over", "off", "offInh", "re"] as const).map(stateGlyph), ["=", "●", "⌀", "⌀", "↺"]);
});

test("les rôles sont rangés par palier de modèle, le plus lent d'abord, sans palier vide", () => {
  assert.deepEqual(roleTiers(view).map((t) => [t.key, t.id, t.rows.map((r) => r.key)]), [
    ["slow", "claude-slow-5", ["grill", "shaper"]],
    ["default", "claude-default-5", ["build", "review", "card"]],
  ]);
});

test("une ligne de rôle porte un point par board, dans l'ordre des boards, avec son glyphe", () => {
  const row = roleTiers(view).flatMap((t) => t.rows).find((r) => r.key === "review")!;
  assert.deepEqual(row.dots.map((d) => [d.board, d.state, d.glyph]), [["self", "inherit", "="], ["tempo", "over", "●"], ["data", "over", "●"], ["broken", "inherit", "="]]);
  assert.equal(row.skill.none, true);
  assert.equal(row.skill.text, "aucun skill");
});

test("le filtre « Écarts au template seulement » ne garde que les rôles over, off ou re quelque part", () => {
  const keys = (only: boolean) => roleTiers(view, only).flatMap((t) => t.rows.map((r) => r.key));
  assert.deepEqual(keys(false), ["grill", "shaper", "build", "review", "card"]);
  // shaper est désactivé par le template (offInh) mais réactivé dans Data (re) : un écart ; grill et card suivent le template partout.
  assert.deepEqual(keys(true), ["shaper", "build", "review"]);
});

test("le filtre garde un rôle désactivé seulement par le template quand aucun board ne le change : ce n'est pas un écart", () => {
  const only = { ...view, roles: [role("shaper", null, "slow", { enabled: false })] };
  assert.deepEqual(roleTiers(only, true), []);
});

test("un rôle désactivé dans un board : toute cellule y est « sans objet », sauf Actif", () => {
  const d = roleDetail(view, "build")!;
  const at = (field: string, board: string) => d.rows.find((r) => r.field === field)!.cells.find((c) => c.column === board)!;
  for (const field of ["model", "effort", "budget", "skill"]) {
    assert.equal(at(field, "data").kind, "na", field);
    assert.equal(at(field, "data").caption, "sans objet", field);
    assert.equal(at(field, "data").text, "—", field);
  }
  assert.deepEqual([at("enabled", "data").kind, at("enabled", "data").text, at("enabled", "data").glyph, at("enabled", "data").caption], ["off", "non", "⌀", "désactivé ici"]);
  assert.equal(at("model", "self").kind, "inherit");
});

test("la grille de détail : colonnes Template, puis chaque board avec son statut ; budget du template avec son alerte", () => {
  const d = roleDetail(view, "build")!;
  assert.deepEqual(d.columns.map((c) => [c.id, c.label, c.status]), [["template", "Template", "instance"], ["self", "Self", "câblé"], ["tempo", "Tempo", "non câblé"], ["data", "Data", "non câblé"], ["broken", "Broken", "câblé"]]);
  assert.deepEqual(d.rows.map((r) => r.label), ["Modèle", "Effort", "Budget", "Skill", "Actif"]);
  const tpl = (field: string) => d.rows.find((r) => r.field === field)!.cells[0]!;
  assert.deepEqual([tpl("model").text, tpl("model").sub, tpl("model").source], ["default", "default-5", "operating/model-policy.json"]);
  assert.deepEqual([tpl("budget").text, tpl("budget").sub, tpl("budget").source], ["30 $", "alerte 10 $", "guildery.conf SESSION_BUDGET_USD"]);
  assert.equal(roleDetail(view, "card")!.rows.find((r) => r.field === "budget")!.cells[0]!.sub, "60 $ par carte");
  assert.equal(roleDetail(view, "nope"), null);
});

test("la cellule skill porte « non appliqué », la cellule actif non", () => {
  const d = roleDetail(view, "review")!;
  const cells = (field: string) => d.rows.find((r) => r.field === field)!.cells;
  assert.ok(cells("skill").every((c) => c.marks.includes("non appliqué")));
  assert.equal(cells("skill").find((c) => c.column === "data")!.text, "tdd");
  assert.ok(cells("enabled").every((c) => !c.marks.includes("non appliqué")));
  assert.equal(cells("skill")[0]!.text, "aucun skill");
});

test("une surcharge de modèle sur un board non câblé (le cœur la dit non appliquée) est marquée sans effet, une seule fois ; sur un board câblé, non", () => {
  const d = roleDetail(view, "review")!;
  const model = d.rows.find((r) => r.field === "model")!.cells.find((c) => c.column === "data")!;
  assert.deepEqual([model.kind, model.text, model.caption, model.marks], ["over", "scout", "surchargé", ["sans effet tant que le board n'est pas câblé"]]);
  const wiredView = { ...view, boards: view.boards.map((b) => (b.id === "data" ? { ...b, wired: true, why: null } : b)) };
  const wired = roleDetail(wiredView, "review")!.rows.find((r) => r.field === "model")!.cells.find((c) => c.column === "data")!;
  assert.deepEqual(wired.marks, ["non appliqué"]);   // wired is the board's; the core still says this field is not applied (applied: false)
  const live = { ...view, roles: view.roles.map((r) => (r.key === "review" ? { ...r, boards: { ...r.boards, data: { ...r.boards.data!, model: over("scout", "contexts/data.json") } } } : r)), boards: wiredView.boards };
  assert.deepEqual(roleDetail(live, "review")!.rows.find((r) => r.field === "model")!.cells.find((c) => c.column === "data")!.marks, []);
});

test("la note des boards non câblés dit pourquoi : aucun lancement ne les passe", () => {
  assert.equal(notWiredNote(view), "Surcharges sans effet : Tempo, Data (aucun lancement ne passe encore ce board).");
  assert.equal(notWiredNote({ ...view, boards: [view.boards[0]!] }), null);
  const mixed = { ...view, boards: [view.boards[0]!, { ...data, why: "board déclaré non câblé (status declared-not-wired)" }, { ...view.boards[1]!, why: "aucun lancement ne passe encore ce board" }] };
  assert.equal(notWiredNote(mixed), "Surcharges sans effet : Data, Tempo (board déclaré non câblé (status declared-not-wired) ; aucun lancement ne passe encore ce board).");
});

test("le résumé d'un board : champs surchargés, rôles désactivés, réactivés", () => {
  assert.equal(boardSummary({ ...data, wired: true, summary: { fields: 2, disabled: 1, reenabled: 0 } }), "2 champs surchargés · 1 rôle désactivé");
  assert.equal(boardSummary({ ...data, wired: true, summary: { fields: 1, disabled: 2, reenabled: 1 } }), "1 champ surchargé · 2 rôles désactivés · 1 rôle réactivé");
  assert.equal(boardSummary(view.boards[0]!), "Aucune surcharge");
});

test("le résumé d'un board non câblé qui porte des surcharges finit par « sans effet tant que le board n'est pas câblé »", () => {
  assert.equal(boardSummary(data), "2 champs surchargés · 1 rôle désactivé · 1 rôle réactivé, sans effet tant que le board n'est pas câblé");
  assert.equal(boardSummary(board("none", "None", { wired: false })), "Aucune surcharge");
});

test("un board avec fautes dit « bloc roles invalide » et ne montre aucune surcharge", () => {
  const broken = view.boards[3]!;
  assert.equal(boardSummary(broken), "bloc roles invalide");
  const row = roleTiers(view).flatMap((t) => t.rows).find((r) => r.key === "review")!;
  assert.equal(row.dots.find((d) => d.board === "broken")!.state, "inherit");
  const cell = roleDetail(view, "review")!.rows.find((r) => r.field === "model")!.cells.find((c) => c.column === "broken")!;
  assert.equal(cell.kind, "inherit");
  assert.equal(roleDetail(view, "review")!.meaning.find((m) => m.board === "broken")!.text, "bloc roles invalide : aucune surcharge n'est lue.");
});

test("la phrase d'un rôle par board : suit le template, surchargé (champs nommés et fichier), désactivé", () => {
  const meaning = (key: string) => Object.fromEntries(roleDetail(view, key)!.meaning.map((m) => [m.board, m.text]));
  assert.equal(meaning("review").self, "Suit le template, aucun champ surchargé.");
  assert.equal(meaning("review").data, "2 champs surchargés (modèle, skill), le reste est hérité du template. Modifié dans contexts/data.json");
  assert.equal(meaning("build").data, "Désactivé : build ne se lance pas dans ce board, les autres champs n'y comptent plus (sans effet : board non câblé).");
  assert.equal(meaning("shaper").data, "Réactivé : shaper se lance dans ce board, alors que le template le désactive (sans effet : board non câblé).");
  assert.equal(meaning("shaper").self, "Désactivé par le template : shaper ne se lance dans aucun board qui ne le réactive pas.");
});

test("la phrase désactivé / réactivé d'un board câblé n'ajoute rien : seul un board non câblé la dit sans effet", () => {
  const wiredData = { ...view, boards: view.boards.map((b) => (b.id === "data" ? { ...b, wired: true, why: null, status: null } : b)) };
  const meaning = (key: string) => Object.fromEntries(roleDetail(wiredData, key)!.meaning.map((m) => [m.board, m.text]));
  assert.equal(meaning("build").data, "Désactivé : build ne se lance pas dans ce board, les autres champs n'y comptent plus.");
  assert.equal(meaning("shaper").data, "Réactivé : shaper se lance dans ce board, alors que le template le désactive.");
  assert.equal(meaning("shaper").self, "Désactivé par le template : shaper ne se lance dans aucun board qui ne le réactive pas.");   // le template s'applique sans contexte : vrai aussi quand le board n'est pas câblé
});

test("la démo est à la forme de GET /api/roles et ses résumés disent ce que ses rôles portent", async () => {
  const { demoRoles } = await import("../data/mock.ts");
  assert.ok(demoRoles.roles.length > 0);
  assert.deepEqual(demoRoles.boards.map((b) => b.id), ["self", "tempo"]);
  const states = new Set(demoRoles.roles.flatMap((r) => Object.values(r.boards).map((b) => b!.state)));
  for (const s of ["inherit", "over", "off", "offInh", "re"] as const) assert.ok(states.has(s), `la démo montre l'état ${s}`);
  assert.ok(demoRoles.roles.some((r) => r.boards.tempo!.skill.state === "over" && !r.boards.tempo!.skill.applied), "la démo montre un skill surchargé non appliqué");
  assert.ok(demoRoles.roles.every((r) => !("data" in r.boards)), "la démo n'a pas de board data");
  for (const b of demoRoles.boards) {
    const on = demoRoles.roles.map((r) => r.boards[b.id]!);
    const fields = on.filter((r) => r.state !== "off" && r.state !== "offInh").reduce((n, r) => n + (["model", "effort", "budget", "skill"] as const).filter((f) => r[f].state === "over").length, 0);
    assert.deepEqual(b.summary, { fields, disabled: on.filter((r) => r.state === "off").length, reenabled: on.filter((r) => r.state === "re").length }, b.id);
  }
  assert.ok(roleDetail(demoRoles, "build"));
  assert.ok(roleTiers(demoRoles, true).length > 0);
});

// La sous-navigation, le fil d'Ariane et la page décident du libellé et du « À venir » par le même helper.
test("test_the_tab_label_is_roles_et_modeles : l'onglet garde l'URL ?s=profiles et change de libellé", () => {
  assert.equal(settingsTab("profiles").label, "Rôles et modèles");
  assert.equal(settingsTab("profiles").to, "/instance?s=profiles");
  assert.equal(settingsTab("ext").label, "Extensions");
  assert.deepEqual(settingsTab("inconnu"), settingsTab("general"));   // un ?s= inconnu s'affiche « Général », comme avant l'onglet
  assert.equal(settingsTab("inconnu").label, "Général");
});

test("test_the_live_tab_is_served_only_when_roles_models_is_provided", () => {
  const has = (...caps: string[]) => (c: string) => caps.includes(c);
  assert.equal(soonFor("profiles", true, has()), true);
  assert.equal(soonFor("profiles", true, has("settings-read", "extensions-registry")), true);
  assert.equal(soonFor("profiles", true, has("roles-models")), false);
  assert.equal(soonFor("profiles", false, has()), false, "en démo, la page montre son exemple");
  assert.equal(soonFor("skin", true, has()), false, "l'apparence est un réglage local de la console");
  assert.equal(soonFor("ext", true, has("roles-models")), true);
  assert.equal(soonFor("general", true, has("settings-read")), false);
  assert.equal(soonFor("general", true, has("settings-read"), true), true, "le cœur n'a pas pu lire Général");
});
