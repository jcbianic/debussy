import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Recruits from "./Recruits.vue";
import RecruitPills from "./RecruitPills.vue";

const recruit = (agent: string, o: Partial<{ working: boolean; awaits: boolean; posts: string[]; department: string; missions: number; reliefs: number; has_face: boolean }> = {}) =>
  ({ agent, agent_name: agent.toUpperCase(), posts: ["Board Steward"], department: "", working: false, awaits: false, has_face: false, missions: 0, reliefs: 0, ...o });

test("the rail lists every recruit with its posts, the head crowned, its count in the gutter, and none when nobody is recruited", async () => {
  const recruits = [recruit("ravel"), recruit("satie", { posts: ["Stage Steward todo", "Stage Steward done"], working: true })];
  const { find, findAll } = await mount(Recruits, { recruits, head: "ravel" });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /RAVEL\s*Board Steward/);
  assert.match(rows[1]!.textContent!, /SATIE\s*Stage Steward todo, Stage Steward done/);
  assert.ok(rows[0]!.querySelector("[data-head]"));
  assert.equal(rows[1]!.querySelector("[data-head]"), null);
  assert.equal(rows[0]!.querySelector("[data-working]"), null);
  assert.ok(rows[1]!.querySelector("[data-working]"));
  assert.equal(rows[1]!.textContent!.includes("en service"), false);   // « au travail » is a dot, no more a pill
  assert.equal(find(".fold__head b")!.textContent, "2");   // the gutter's count
});

test("the team's order is the brick's, and a recruit holding no post says its department, in the rail and in the header's tip", async () => {
  const recruits = [recruit("ravel"), recruit("farrenc", { posts: [], department: "Tech" }), recruit("bach", { posts: [], department: "" })];
  const { findAll } = await mount(Recruits, { recruits, head: "ravel" });
  const rows = findAll("[data-test=board-recruit]");
  assert.deepEqual(rows.map((r) => r.querySelector(".board-recruit__name")!.textContent), ["RAVEL", "FARRENC", "BACH"]);   // no sort
  assert.equal(rows[1]!.querySelector(".board-recruit__posts")!.textContent, "Tech");
  assert.equal(rows[2]!.querySelector(".board-recruit__posts")!.textContent, "");
  const pill = await mount(RecruitPills, { shown: [recruits[1]!], more: [recruits[2]!] });
  assert.equal(pill.find("[data-test=board-recruit-tip]")!.textContent, "FARRENCTech");
});

test("the empty states speak of neither a function nor a post", async () => {
  const empty = await mount(Recruits, { recruits: [], head: undefined });
  assert.doesNotMatch(empty.find("[data-test=board-recruits-empty]")!.textContent!, /fonction|poste/i);
  const none = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [] });
  assert.doesNotMatch(none.find("[data-test=board-recruit-none]")!.textContent!, /fonction|poste/i);
});

test("a board without recruit still shows the Recrues fold with its + and an empty state", async () => {
  const { find } = await mount(Recruits, { recruits: [], head: undefined });
  assert.ok(find("[data-test=board-recruit-add]"));
  assert.equal(find("[data-test=board-recruit]"), null);
  assert.match(find("[data-test=board-recruits-empty]")!.textContent!, /Aucune recrue/);
});

test("a recruit shows its face or its initial", async () => {
  const { findAll } = await mount(Recruits, { recruits: [recruit("ravel", { has_face: true }), recruit("satie")], head: "ravel" });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(rows[0]!.querySelector("img")!.getAttribute("src"), "/api/agents/ravel/face");
  assert.equal(rows[1]!.querySelector("img"), null);
  assert.equal(rows[1]!.querySelector(".persona__initial")!.textContent, "S");   // the name's initial
});

test("the number of its cards in progress is absent at zero, and the reliefs are in its tip, not in the number", async () => {
  const { findAll } = await mount(Recruits, { recruits: [recruit("ravel", { missions: 3, reliefs: 2 }), recruit("satie", { reliefs: 1 })], head: "ravel" });
  const [ravel, satie] = findAll("[data-test=board-recruit]");
  const count = ravel!.querySelector("[data-test=board-recruit-missions]")!;
  assert.equal(count.textContent, "3");
  assert.equal(count.getAttribute("title"), "3 cartes en cours, 2 relèves");
  assert.equal(satie!.querySelector("[data-test=board-recruit-missions]"), null);   // a relief alone is no card
});

test("a line says it all to a screen reader: the name, at work, the cards in progress", async () => {
  const { findAll } = await mount(Recruits, { recruits: [recruit("farrenc", { missions: 2, working: true }), recruit("ravel", { missions: 1 }), recruit("satie", { working: true }), recruit("lucie")], head: "ravel" });
  assert.deepEqual(findAll("[data-test=board-recruit]").map((r) => r.getAttribute("aria-label")), [
    "FARRENC, au travail, 2 cartes en cours", "RAVEL, 1 carte en cours", "SATIE, au travail", "LUCIE",
  ]);
});

test("every recruit leads to its page by its face and asks for its panel by « Converser »", async () => {
  const { findAll, emitted } = await mount(Recruits, { recruits: [recruit("ravel"), recruit("lucie")], head: "ravel" });
  const rows = findAll("[data-test=board-recruit]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=board-recruit-page]")!.getAttribute("href")), ["/organisation/ravel", "/organisation/lucie"]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=talk-button]")!.getAttribute("aria-label")), ["Converser avec RAVEL", "Converser avec LUCIE"]);
  (rows[1]!.querySelector("[data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["lucie"]]);
});

test("the header draws the recruits that fit as a stack of faces, then +N with the others in its popover; each has « Converser »", async () => {
  const { find, findAll, emitted } = await mount(RecruitPills, { shown: [recruit("satie", { working: true, posts: ["Stage Steward todo"] }), recruit("lucie")], more: [recruit("faure"), recruit("debussy")] });
  const faces = findAll("[data-test=board-recruit-pills] > [data-test=board-recruit-item] > [data-test=board-recruit-pill]");
  assert.equal(find("[data-test=board-recruit-pills]")!.getAttribute("role"), "group");
  assert.deepEqual(faces.map((p) => p.getAttribute("aria-label")), ["Voir SATIE : sa page", "Voir LUCIE : sa page"]);
  assert.deepEqual(faces.map((p) => p.getAttribute("href")), ["/organisation/satie", "/organisation/lucie"]);   // the pill keeps its link
  assert.equal(faces[0]!.getAttribute("data-working"), "true");
  assert.equal(faces[0]!.querySelector("[data-test=board-recruit-tip]")!.textContent, "SATIEStage Steward todo");   // the name and the posts, on hover and focus
  (find("[data-test=board-recruit-pills] > [data-test=board-recruit-item] [data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["satie"]]);
  assert.equal(find("[data-test=board-recruit-more]")!.textContent, "+2");
  const named = findAll("[data-test=board-recruit-more-list] [data-test=board-recruit-pill]");
  assert.deepEqual(named.map((p) => p.textContent!.trim()), ["FAURE", "DEBUSSY"]);
  (findAll("[data-test=board-recruit-more-list] [data-test=talk-button]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.open, [["satie"], ["debussy"]]);
});

test("the header draws nothing for a steward alone, and no +N when everything fits", async () => {
  assert.equal((await mount(RecruitPills, { shown: [], more: [] })).find("[data-test=board-recruit-pills]"), null);
  assert.equal((await mount(RecruitPills, { shown: [recruit("satie")], more: [] })).find("[data-test=board-recruit-more]"), null);
});

test("the head is crowned, leads to its page and asks for the steward's panel like the others", async () => {
  const { findAll, find, emitted } = await mount(Recruits, { recruits: [recruit("board-steward"), recruit("lucie")], head: "board-steward" });
  assert.equal(findAll("[data-head]").length, 1);
  assert.equal(findAll("[data-test=board-recruit-page]").length, 2);
  (find("[data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["board-steward"]]);
});

const option = (agent: string) => ({ agent, agent_name: agent.toUpperCase(), has_face: false });

test("the + beside the title asks to open the list of the agents to recruit into the team, and says so when none is left", async () => {
  const { find, emitted } = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: false });
  assert.equal(find("[data-test=board-recruit-pick]"), null);
  (find("[data-test=board-recruit-add]") as HTMLElement).click();
  assert.equal(emitted.toggle?.length, 1);
  const open = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [option("farrenc"), option("chopin")] });
  assert.match(open.find("[data-test=board-recruit-pick]")!.textContent!, /Recruter dans l'équipe/);
  const rows = open.findAll("[data-test=board-recruit-option]");
  assert.deepEqual(rows.map((r) => r.querySelector(".board-recruit__name")!.textContent), ["FARRENC farrenc", "CHOPIN chopin"]);   // the name, then its id
  const none = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [] });
  assert.ok(none.find("[data-test=board-recruit-none]"));
});

test("one click on an agent recruits it: no second step", async () => {
  const farrenc = option("farrenc");
  const { findAll, emitted } = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [farrenc] });
  (findAll("[data-test=board-recruit-option]")[0] as HTMLElement).click();
  assert.deepEqual(emitted.recruit, [[farrenc]]);
  assert.equal(findAll("[data-test=board-recruit-post]").length, 0);
});

test("a refusal is shown, and the recruit just added is marked", async () => {
  const { find } = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [option("a")], failure: "déjà recruté" });
  assert.equal(find("[data-test=board-recruit-failure]")!.textContent!.trim(), "déjà recruté");
  const marked = await mount(Recruits, { recruits: [recruit("ravel"), recruit("satie")], head: "ravel", added: "satie" });
  assert.equal(marked.findAll("[data-test=board-recruit]")[1]!.getAttribute("data-new"), "true");
});

test("each line's ⋯ menu offers its page and a dismissal that asks to be confirmed in the menu", async () => {
  const { findAll, find, emitted } = await mount(Recruits, { recruits: [recruit("ravel"), recruit("farrenc", { posts: [], department: "Tech" })], head: "ravel" });
  assert.equal(find("[data-test=board-recruit-menu]"), null);
  (findAll("[data-test=board-recruit-more]")[1] as HTMLElement).click();
  await nextTick();
  assert.equal(find("[data-test=board-recruit-menu-page]")!.getAttribute("href"), "/organisation/farrenc");
  const dismiss = find("[data-test=board-recruit-dismiss]") as HTMLButtonElement;
  assert.equal(dismiss.textContent!.trim(), "Renvoyer du board");
  dismiss.click();
  await nextTick();
  assert.deepEqual(emitted.dismiss ?? [], []);   // not yet: it asks
  assert.equal(dismiss.textContent!.trim(), "Confirmer le renvoi");
  dismiss.click();
  await nextTick();
  assert.deepEqual(emitted.dismiss, [["farrenc"]]);
  assert.equal(find("[data-test=board-recruit-menu]"), null);
});

test("a holder cannot be dismissed: the button is greyed and the reason is in the menu", async () => {
  const { findAll, find, emitted } = await mount(Recruits, { recruits: [recruit("ravel", { posts: ["Board Steward"] })], head: "ravel" });
  (findAll("[data-test=board-recruit-more]")[0] as HTMLElement).click();
  await nextTick();
  const dismiss = find("[data-test=board-recruit-dismiss]") as HTMLButtonElement;
  assert.equal(dismiss.disabled, true);
  assert.match(find("[data-test=board-recruit-kept]")!.textContent!, /tient le poste Board Steward : il se libère depuis la page Configurer/);
  dismiss.click();
  assert.equal(emitted.dismiss, undefined);
});

test("after an edit one line says where it was written, and a first recruitment warns that the team bounds the delegations", async () => {
  const quiet = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel" });
  assert.equal(quiet.find("[data-test=board-recruit-written]"), null);
  assert.equal(quiet.find("[data-test=board-recruit-bound]"), null);
  const done = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", written: "boards/flux.toml", warned: true });
  assert.equal(done.find("[data-test=board-recruit-written]")!.textContent!.trim(), "Écrit dans boards/flux.toml, pas encore commité.");
  assert.equal(done.find("[data-test=board-recruit-bound]")!.textContent!.trim(), "L'équipe borne désormais les délégations.");
});

test("the number is a button, pressed while its agent's cards are the ones shown, and a click asks for the filter", async () => {
  const { findAll, emitted, set } = await mount(Recruits, { recruits: [recruit("farrenc", { missions: 2 }), recruit("ravel", { missions: 1 })], head: "ravel", agent: "" });
  const [farrenc, ravel] = findAll("[data-test=board-recruit-missions]") as HTMLButtonElement[];
  assert.equal(farrenc!.tagName, "BUTTON");
  assert.deepEqual([farrenc!.getAttribute("aria-pressed"), ravel!.getAttribute("aria-pressed")], ["false", "false"]);
  assert.equal(farrenc!.getAttribute("aria-label"), "Voir les 2 cartes en cours de FARRENC");
  farrenc!.click();
  assert.deepEqual(emitted.filter, [["farrenc"]]);
  await set({ agent: "farrenc" });
  const [on, off] = findAll("[data-test=board-recruit-missions]");
  assert.deepEqual([on!.getAttribute("aria-pressed"), off!.getAttribute("aria-pressed")], ["true", "false"]);
  (on as HTMLButtonElement).click();
  assert.deepEqual(emitted.filter, [["farrenc"], ["farrenc"]]);   // the page reads the second click: same agent, filter off
});

test("a line is a link and four neighbouring buttons, none inside another: the page (the face), the id to copy, « Converser », the filter (the number), the menu", async () => {
  const { find, emitted } = await mount(Recruits, { recruits: [recruit("farrenc", { missions: 2 })], head: "ravel" });
  const row = find("[data-test=board-recruit]")!;
  const buttons = [...row.querySelectorAll("button")];
  assert.deepEqual(buttons.map((b) => b.getAttribute("data-test")), ["copy-id", "talk-button", "board-recruit-missions", "board-recruit-more"]);
  assert.equal(buttons.filter((b) => b.querySelector("button")).length, 0);
  assert.equal(row.querySelector("[data-test=board-recruit-page]")!.getAttribute("href"), "/organisation/farrenc");   // the face, with the name and the posts beside it
  (buttons[1] as HTMLElement).click();   // « Converser »
  assert.deepEqual(emitted.open, [["farrenc"]]);
});

test("a recruit a conversation of the board waits on is marked « vous attend », apart from the dot at work, in the rail and in the header", async () => {
  const rail = await mount(Recruits, { recruits: [recruit("ravel", { working: true }), recruit("satie", { awaits: true }), recruit("lucie", { awaits: true, working: true, missions: 1 })] });
  const rows = rail.findAll("[data-test=board-recruit]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-awaits]") !== null), [false, true, true]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-working]") !== null), [true, false, true]);   // two marks, two attributes: never one dot for both
  assert.deepEqual(rows.map((r) => r.getAttribute("aria-label")), ["RAVEL, au travail", "SATIE, vous attend", "LUCIE, au travail, vous attend, 1 carte en cours"]);
  const header = await mount(RecruitPills, { shown: [recruit("satie", { awaits: true }), recruit("lucie")], more: [recruit("faure", { awaits: true })] });
  const faces = header.findAll("[data-test=board-recruit-pills] > [data-test=board-recruit-item] > [data-test=board-recruit-pill]");
  assert.equal(faces[0]!.getAttribute("data-awaits"), "true");
  assert.equal(faces[1]!.getAttribute("data-awaits"), null);
  assert.equal(faces[0]!.getAttribute("aria-label"), "Voir SATIE : sa page : vous attend");
  assert.equal(header.find("[data-test=board-recruit-more]")!.getAttribute("data-awaits"), "true");   // a recruit in the fold still shows it on « +N »
});

test("a recruit gives its id to copy, and an agent to recruit shows its name with its id beside it", async () => {
  const { findAll, find, emitted } = await mount(Recruits, { recruits: [recruit("k7m2qx"), recruit("b3xk9d")], head: "k7m2qx", adding: true, options: [{ agent: "m4n8pr", agent_name: "Fauré", has_face: false }] });
  (findAll("[data-test=board-recruit] [data-test=copy-id]")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["b3xk9d"]]);
  assert.match(find("[data-test=board-recruit-option]")!.textContent!, /Fauré\s*m4n8pr/);
  assert.equal(find("[data-test=board-recruit-option-id]")!.className.includes("mono"), true);
});
