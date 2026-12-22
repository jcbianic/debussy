import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, nextTick, ref } from "vue";
import { mount } from "../../../../test/mount.ts";
import { trackCardWalkStory } from "./trackCardWalkStory.ts";

// happy-dom lays nothing out: the zone's box and the links' are set by hand, in the window's coordinates.
const box = (el: Element, top: number, height: number) => { el.getBoundingClientRect = () => ({ top, bottom: top + height, height }) as DOMRect; };
const sized = (el: HTMLElement, client: number, scroll: number) => { Object.defineProperty(el, "clientHeight", { value: client, configurable: true }); Object.defineProperty(el, "scrollHeight", { value: scroll, configurable: true }); };

// A story of one file and two anchors. `tall`: the list scrolls by itself; else the panel is too low and the whole story does.
async function story(tall: boolean) {
  const reading = ref<number>();
  const root = ref<HTMLElement>();
  const scrolled: unknown[] = [];
  const Story = defineComponent({
    setup() {
      trackCardWalkStory(() => root.value, () => reading.value);
      const link = (j: number) => h("li", [h("a", { class: "card-walk__chunk", "aria-current": reading.value === j ? "location" : undefined })]);
      return () => h("div", { ref: root, style: tall ? "" : "overflow-y: auto" }, [
        h("ol", { class: "card-walk__files", style: tall ? "overflow-y: auto" : "" }, [h("li", [h("a"), h("ul", [link(0), link(1)])])]),
      ]);
    },
  });
  const { find, findAll } = await mount(Story);
  const whole = root.value!, list = find(".card-walk__files") as HTMLElement;
  const zone = tall ? list : whole;
  for (const el of [whole, list]) { sized(el, 200, 200); el.scrollIntoView = () => { scrolled.push(el); }; }
  sized(zone, 200, 600);
  box(zone, 100, 200);
  const head = find(".card-walk__files > li > a") as HTMLElement;
  box(head, 140, 20);
  const [first, second] = findAll(".card-walk__chunk") as HTMLElement[];
  for (const a of [first!, second!]) a.scrollIntoView = () => { scrolled.push(a); };
  const read = async (j: number | undefined) => { reading.value = j; await nextTick(); await nextTick(); };
  return { zone, whole, list, first: first!, second: second!, head, scrolled, read };
}

test("624 the anchor read out of the list's window scrolls the list to it, one in sight does not, and nothing else moves", async () => {
  const { zone, first, second, head, scrolled, read } = await story(true);
  box(first, 150, 20);
  await read(0);
  assert.equal(zone.scrollTop, 0);
  box(second, 400, 20);
  await read(1);
  assert.equal(zone.scrollTop, 152, "400 + 20 - 300, plus the gap");
  box(first, 40, 20);
  box(head, 10, 20);
  await read(0);
  assert.equal(zone.scrollTop, 30, "back up: 152 - (100 + 32 - 10), up to the head of its file");
  assert.deepEqual(scrolled, [], "scrollIntoView would move the diff too");
});

test("624 in a panel too low, the whole story follows, and stays on the why at the step's first anchor", async () => {
  const { zone, list, first, second, read } = await story(false);
  box(first, 400, 20);
  await read(0);
  assert.equal(zone.scrollTop, 0);
  box(second, 400, 20);
  await read(1);
  assert.equal(zone.scrollTop, 152);
  assert.equal(list.scrollTop, 0);
});

test("624 the list says where it goes on: below, above, both", async () => {
  const { zone } = await story(true);
  const at = async (top: number) => { zone.scrollTop = top; zone.dispatchEvent(new Event("scroll")); await nextTick(); return zone.getAttribute("data-fade"); };
  assert.equal(await at(0), "end");
  assert.equal(await at(100), "both");
  assert.equal(await at(400), "start");
});

test("624 the list keeps a useful height as it gives way, no more than what it holds", async () => {
  const { list, read } = await story(true);
  await read(0);
  const min = () => list.style.getPropertyValue("--sk-walk-list-min");
  assert.equal(min(), "120px");
  assert.equal(list.style.minHeight, "", "the sheet alone says where it applies");
  sized(list, 40, 40);
  await read(1);
  assert.equal(min(), "40px");
});

test("624 back at the step's first anchor, a scrolled column returns to the why and the point of attention", async () => {
  const { whole, read } = await story(true);
  whole.style.overflowY = "auto";
  sized(whole, 300, 500);
  whole.scrollTop = 180;
  await read(0);
  assert.equal(whole.scrollTop, 0);
});

test("624 where the column does not hold it all, it scrolls too, to the anchor the list brought", async () => {
  const { zone, whole, first, second, read } = await story(true);
  whole.style.overflowY = "auto";
  sized(whole, 300, 340);
  box(whole, 0, 300);
  box(first, 150, 20);
  await read(0);
  assert.equal(whole.scrollTop, 0, "at the step's first anchor it stays on the why");
  box(second, 400, 20);
  await read(1);
  assert.equal(zone.scrollTop, 152);
  assert.equal(whole.scrollTop, 152, "400 + 20 - 300, plus the gap");
});
