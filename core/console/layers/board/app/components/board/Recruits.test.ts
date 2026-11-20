import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Recruits from "./Recruits.vue";
import RecruitPills from "./RecruitPills.vue";

const recruit = (agent: string, o: Partial<{ on_duty: boolean; posts: string[]; department: string; assignments: number; has_face: boolean }> = {}) =>
  ({ agent, agent_name: agent.toUpperCase(), posts: ["Board Steward"], department: "", on_duty: false, has_face: false, assignments: 0, ...o });

test("the rail lists every recruit with its posts, the head crowned, its count in the gutter, and none when nobody is recruited", async () => {
  const recruits = [recruit("ravel"), recruit("satie", { posts: ["Stage Steward todo", "Stage Steward done"], on_duty: true })];
  const { find, findAll } = await mount(Recruits, { recruits, head: "ravel" });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /RAVEL\s*Board Steward/);
  assert.match(rows[1]!.textContent!, /SATIE\s*Stage Steward todo, Stage Steward done/);
  assert.ok(rows[0]!.querySelector("[data-head]"));
  assert.equal(rows[1]!.querySelector("[data-head]"), null);
  assert.equal(rows[0]!.querySelector("[data-test=board-recruit-duty]"), null);
  assert.ok(rows[1]!.querySelector("[data-test=board-recruit-duty]"));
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

test("a recruit shows its face or its initial, and the number of its live assignments only when there is one", async () => {
  const { findAll } = await mount(Recruits, { recruits: [recruit("ravel", { has_face: true, assignments: 3 }), recruit("satie")], head: "ravel" });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(rows[0]!.querySelector("img")!.getAttribute("src"), "/api/agents/ravel/face");
  assert.equal(rows[0]!.querySelector("[data-test=board-recruit-assignments]")!.textContent, "3");
  assert.equal(rows[1]!.querySelector("img"), null);
  assert.equal(rows[1]!.querySelector(".persona__initial")!.textContent, "S");   // the name's initial
  assert.equal(rows[1]!.querySelector("[data-test=board-recruit-assignments]"), null);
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
  const { find, findAll, emitted } = await mount(RecruitPills, { shown: [recruit("satie", { on_duty: true, posts: ["Stage Steward todo"] }), recruit("lucie")], more: [recruit("faure"), recruit("debussy")] });
  const faces = findAll("[data-test=board-recruit-pills] > [data-test=board-recruit-item] > [data-test=board-recruit-pill]");
  assert.equal(find("[data-test=board-recruit-pills]")!.getAttribute("role"), "group");
  assert.deepEqual(faces.map((p) => p.getAttribute("aria-label")), ["Voir SATIE : sa page", "Voir LUCIE : sa page"]);
  assert.deepEqual(faces.map((p) => p.getAttribute("href")), ["/organisation/satie", "/organisation/lucie"]);   // the pill keeps its link
  assert.equal(faces[0]!.getAttribute("data-duty"), "true");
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

const option = (agent: string, posts: string[] = ["Board Steward"]) => ({ agent, agent_name: agent.toUpperCase(), posts, has_face: false });

test("the + beside the title asks to open the list, which shows each agent's name and the posts it could enter, and says so when none is left", async () => {
  const { find, findAll, emitted } = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: false });
  assert.equal(find("[data-test=board-recruit-pick]"), null);
  (find("[data-test=board-recruit-add]") as HTMLElement).click();
  assert.equal(emitted.toggle?.length, 1);
  const open = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [option("farrenc"), option("chopin", ["A", "B"])] });
  const rows = open.findAll("[data-test=board-recruit-option]");
  assert.match(rows[0]!.textContent!, /FARRENC\s*farrenc\s*Board Steward$/);
  assert.match(rows[1]!.textContent!, /CHOPIN\s*chopin\s*A · B/);
  assert.equal(findAll("[data-test=board-recruit-none]").length, 0);
  const none = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [] });
  assert.ok(none.find("[data-test=board-recruit-none]"));
});

test("choosing an agent emits it; for several posts a second step lists them, asks which, and goes back", async () => {
  const many = option("chopin", ["Stage Steward A", "Stage Steward B"]);
  const { findAll, emitted } = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [many] });
  (findAll("[data-test=board-recruit-option]")[0] as HTMLElement).click();
  assert.deepEqual(emitted.choose, [[many]]);
  const second = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [many], step: many });
  assert.equal(second.findAll("[data-test=board-recruit-option]").length, 0);
  const posts = second.findAll("[data-test=board-recruit-post]");
  assert.deepEqual(posts.map((p) => p.textContent!.trim()), ["Stage Steward A", "Stage Steward B"]);
  (posts[1] as HTMLElement).click();
  assert.deepEqual(second.emitted.recruit, [[many, "Stage Steward B"]]);
  (second.find("[data-test=board-recruit-back]") as HTMLElement).click();
  assert.equal(second.emitted.back?.length, 1);
});

test("a refusal is shown in the list, and the recruit just added is marked", async () => {
  const { find } = await mount(Recruits, { recruits: [recruit("ravel")], head: "ravel", adding: true, options: [option("a")], failure: "déjà recruté" });
  assert.equal(find("[data-test=board-recruit-failure]")!.textContent!.trim(), "déjà recruté");
  const marked = await mount(Recruits, { recruits: [recruit("ravel"), recruit("satie")], head: "ravel", added: "satie" });
  assert.equal(marked.findAll("[data-test=board-recruit]")[1]!.getAttribute("data-new"), "true");
});

test("a recruit gives its id to copy, and an agent to recruit shows its name with its id beside it", async () => {
  const { findAll, find, emitted } = await mount(Recruits, { recruits: [recruit("k7m2qx"), recruit("b3xk9d")], head: "k7m2qx", adding: true, options: [{ agent: "m4n8pr", agent_name: "Fauré", posts: ["Task Steward"], has_face: false }] });
  (findAll("[data-test=board-recruit] [data-test=copy-id]")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["b3xk9d"]]);
  assert.match(find("[data-test=board-recruit-option]")!.textContent!, /Fauré\s*m4n8pr/);
  assert.equal(find("[data-test=board-recruit-option-id]")!.className.includes("mono"), true);
});
