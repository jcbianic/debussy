import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, nuxt, startEach } from "../../test/composable.ts";
import { useAskedPage } from "./useGateway.ts";
import { useLead } from "./useLead.ts";

startEach(import.meta.url);

const mountLead = async () => {
  const { result, unmount } = await mountComposable(() => ({ lead: useLead(), asked: useAskedPage() }));
  const click = (address: string) => { result.asked.value = address; };   // the page asked for is not there yet
  const go = (address: string) => { click(address); nuxt.route.path = address.replace(/[?#].*/, ""); };
  return { lead: result.lead, click, go, unmount };
};

test("a gesture leads the reader who is still on its page, as `navigateTo` does", async () => {
  const led: unknown[][] = [];
  nuxt.onNavigate = (...to) => led.push(to);
  const { lead, unmount } = await mountLead();
  await lead()("/cards/12", { replace: true });
  assert.deepEqual(led, [["/cards/12", { replace: true }]]);
  await unmount();
});

test("a tab, a filter or an anchor is still the page, and so is the page come back to", async () => {
  const { lead, go, unmount } = await mountLead();
  for (const meanwhile of [["/boards/self?tab=delivered"], ["/boards/self?q=a#lots"], ["/cards/3", "/boards/self"]]) {
    go("/boards/self");
    const leads = lead();
    meanwhile.forEach(go);
    await leads("/cards/12");
    assert.deepEqual(nuxt.navigations.splice(0), ["/cards/12"], meanwhile.join(" → "));
  }
  await unmount();
});

test("who went elsewhere stays there: on another page, on the way to one from the click, or at the door", async () => {
  const { lead, click, go, unmount } = await mountLead();
  for (const [where, meanwhile] of Object.entries({
    "another page": () => go("/boards/other"),
    "a page asked for, not there yet": () => click("/cards/3"),
    "the door, which is not said to be asked for": () => { nuxt.route.path = "/login"; },
  })) {
    go("/boards/self");
    const leads = lead();
    meanwhile();
    await leads("/cards/12");
    assert.deepEqual(nuxt.navigations, [], where);
  }
  await unmount();
});

test("the page is the one the gesture is sent from: what the header or the menu opens may have been opened on another", async () => {
  const { lead, go, unmount } = await mountLead();
  go("/boards/self");
  await lead()("/cards/12");
  assert.deepEqual(nuxt.navigations, ["/cards/12"]);
  await unmount();
});
