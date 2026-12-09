<script setup lang="ts">
// The versions of a type as a row of chips, the newest on the left: a number, a short time, a dot for what is said of the version (a
// decision taken, or awaited), the number of items of the review waiting on it (`pending`, by version) and « nouvelle » on a version that arrived while reading, else « dernière » on the newest. The one shown is the one selected; a click, or the arrows in the row,
// choose another (→ the older neighbour, ← the newer, Home the newest, End the oldest: no wrap, the focus follows). It knows nothing of the address: it says which version is asked for.
// With many versions the row scrolls sideways (never wraps), keeps the shown chip in view, and shows a chevron on each side where chips are left to see: it scrolls
// by one width and changes nothing else. The vertical wheel is not taken: it scrolls the page. What is said of the version shown (the `aside` slot: who, the decision, a way to its page...) sits to the right of the strip, held to its width, out of what scrolls.
import type { CardShelf } from "../../utils/cards";
import type { ScrollEdges } from "~/utils/scroll";

const { t } = useI18n();
const label = useLabel();
const { shortTime } = useFormat();
const props = defineProps<{ shelf: CardShelf; shown: number; fresh?: readonly number[]; pending?: Readonly<Record<number, number>> }>();
const emit = defineEmits<{ show: [n: number] }>();

const STATES = { ok: tk("card.versions.ok"), bad: tk("card.versions.bad"), awaited: tk("card.versions.awaited") } as const;
const chips = computed(() => [...props.shelf.versions].reverse().map((v) => {
  const state = cardVersionState(props.shelf, v);
  const time = shortTime(v.deposits[0]?.at);
  const waiting = props.pending?.[v.n] ?? 0;
  const said = state ? t("card.versions.chipState", { n: v.n, time, state: label(STATES[state]) }) : t("card.versions.chip", { n: v.n, time });
  return { n: v.n, time, state, waiting, fresh: !!props.fresh?.includes(v.n), label: waiting ? `${said}, ${t("card.versions.pending", { n: waiting })}` : said };
}));
const root = ref<HTMLElement | null>(null);
const edges = ref<ScrollEdges>();
const measure = () => { if (root.value) edges.value = scrollEdges(root.value); };
const toShown = () => root.value?.querySelector<HTMLElement>(`[data-test=card-version-tab-${props.shown}]`)?.scrollIntoView({ inline: "nearest", block: "nearest" });
function page(dir: 1 | -1) {
  if (root.value) root.value.scrollBy({ left: dir * root.value.clientWidth, behavior: "smooth" });
}
watch(() => props.shown, () => nextTick(toShown));
watch(() => props.shelf, () => nextTick(measure));
onMounted(() => {
  toShown();
  measure();
  if (typeof ResizeObserver === "undefined" || !root.value) return;
  const watching = new ResizeObserver(measure);
  watching.observe(root.value);
  onBeforeUnmount(() => watching.disconnect());
});

function go(n: number) {
  emit("show", n);
  root.value?.querySelector<HTMLElement>(`[data-test=card-version-tab-${n}]`)?.focus();
}
function onKey(e: KeyboardEvent, i: number) {
  const to = ({ ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: chips.value.length - 1 } as Record<string, number>)[e.key];
  if (to === undefined) return;
  e.preventDefault();
  const next = chips.value[to];
  if (next && next.n !== props.shown) go(next.n);
}
</script>

<template>
  <div class="card-version-line">
  <div class="card-version-bar">
    <button
      v-if="edges === 'start' || edges === 'both'" type="button" class="card-version-bar__more" data-side="newer" :aria-label="t('card.versions.newer')"
      data-test="card-version-newer" @click="page(-1)"
    ><UIcon name="i-lucide-chevron-left" /></button>
    <div ref="root" class="card-version-row" role="tablist" :aria-label="t('card.versions.row')" data-test="card-version-row" @scroll.passive="measure">
      <button
        v-for="(c, i) in chips" :key="c.n" type="button" role="tab" class="card-version-chip" :aria-selected="c.n === shown" :tabindex="c.n === shown ? 0 : -1"
        :aria-label="c.label" :data-test="`card-version-tab-${c.n}`" @click="emit('show', c.n)" @keydown="onKey($event, i)"
      >
        <span v-if="c.state" class="card-version-chip__dot" :data-state="c.state" />
        <b>{{ `v${c.n}` }}</b>
        <span class="card-version-chip__time">{{ c.time }}</span>
        <span v-if="c.waiting" class="card-version-chip__pending" data-test="card-version-pending">{{ c.waiting }}</span>
        <span v-if="c.fresh" class="card-version-chip__new">{{ t("card.versions.new") }}</span>
        <span v-else-if="i === 0" class="card-version-chip__latest">{{ t("card.versions.last") }}</span>
      </button>
    </div>
    <button
      v-if="edges === 'end' || edges === 'both'" type="button" class="card-version-bar__more" data-side="older" :aria-label="t('card.versions.older')"
      data-test="card-version-older" @click="page(1)"
    ><UIcon name="i-lucide-chevron-right" /></button>
  </div>
  <div v-if="$slots.aside" class="card-version-aside"><slot name="aside" /></div>
  </div>
</template>
