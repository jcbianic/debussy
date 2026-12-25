import { beforeEach, test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, ref } from "vue";
import { nuxt, settle, startEach } from "../../test/composable.ts";
import { mount } from "../../test/mount.ts";
import type { Tally } from "../utils/libraryFilter.ts";
import { provideLibraryBar, useLibraryBar } from "./useLibraryBar.ts";

startEach(import.meta.url);
const instance = (id: string) => { nuxt.states.set("director", ref({ instance: id })); };
beforeEach(() => instance("demo"));

/** The bar of a view of the Library, whose lists the layout holds: two of them, what the tab of the second says in place of its number, and why one was refused. */
async function bar() {
  const skills = ref<Tally | null>(null), connectors = ref<Tally | null>(null), said = ref<string | null>(null), refused = ref<unknown>();
  let held!: ReturnType<typeof useLibraryBar>;
  const View = defineComponent({ setup() { held = useLibraryBar(); return () => null; } });
  await mount(defineComponent({ setup() {
    provideLibraryBar({ tallies: { "agent.libraryPage.viewSkills": skills, "agent.libraryPage.viewConnectors": connectors }, said: { "agent.libraryPage.viewConnectors": said }, refused: () => refused.value, sources: () => ["acme/s"], changed: async () => undefined });
    return () => h(View);
  } }));
  return { skills, connectors, said, refused, props: held.props, counts: () => held.props.value.counts };
}

test("a list refused is said by the bar, and nothing is said to answer no term while one is not read", async () => {
  const { skills, connectors, refused, props } = await bar();
  skills.value = {};
  assert.deepEqual([props.value.found, props.value.failure], [null, ""]);
  refused.value = { data: { detail: "library.toml ne se lit pas" } };
  assert.equal(props.value.failure, "library.toml ne se lit pas");
  refused.value = undefined; connectors.value = {};
  assert.deepEqual([props.value.found, props.value.failure], [0, ""]);
});

test("a page loaded anew draws its tabs with what they said when the reader last saw them all, and says each again as it is read", async () => {
  const first = await bar();
  assert.deepEqual(first.counts(), { Skills: null, Connecteurs: null }, "nothing was ever read: nothing is said");
  first.skills.value = { instance: 3 };
  await settle();
  assert.deepEqual((await bar()).counts(), { Skills: null, Connecteurs: null }, "one of them is not all of them");
  first.connectors.value = { instance: 1 }; first.said.value = "1 défini · 2 du compte";
  await settle();

  const then = await bar();
  assert.deepEqual(then.counts(), { Skills: 3, Connecteurs: "1 défini · 2 du compte" });
  then.skills.value = { instance: 4 };
  assert.deepEqual(then.counts(), { Skills: 4, Connecteurs: "1 défini · 2 du compte" });

  instance("another");
  assert.deepEqual((await bar()).counts(), { Skills: null, Connecteurs: null }, "another instance of the machine has its own");
  instance("demo");
  assert.deepEqual((await bar()).counts(), { Skills: 3, Connecteurs: "1 défini · 2 du compte" });
});

test("a page hydrates on what its server read of the cookie, which the page left may have written since", async () => {
  nuxt.states.set("debussy-library-demo", ref(null)); nuxt.states.set("cookie:debussy-library-demo", ref({ Skills: 3, Connecteurs: 1 }));   // what the payload says, and what the browser has
  assert.deepEqual((await bar()).counts(), { Skills: null, Connecteurs: null });
});

test("a filtered view says of no tab what it said of all: its number comes with its list, and is not kept", async () => {
  const all = await bar();
  all.skills.value = { instance: 3, "acme/s": 2 }; all.connectors.value = { instance: 1 };
  await settle();
  nuxt.route.query = { source: "acme/s" };
  const some = await bar();
  assert.deepEqual(some.counts(), { Skills: null, Connecteurs: null });
  some.skills.value = { instance: 3, "acme/s": 2 }; some.connectors.value = { instance: 1 };
  await settle();
  assert.deepEqual(some.counts(), { Skills: 2, Connecteurs: 0 });
  assert.deepEqual(nuxt.states.get("cookie:debussy-library-demo")!.value, { Skills: 5, Connecteurs: 1 });
  nuxt.route.query = {};
  assert.deepEqual((await bar()).counts(), { Skills: 5, Connecteurs: 1 });
});
