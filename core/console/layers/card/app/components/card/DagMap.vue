<script setup lang="ts">
// The picture of a dag, neutral: it knows boxes (id, title, state, level, needs, a line under the title, a mark per question) and the
// links between them, nothing of cards or answers. Two drawings. The big one: every box a button, set by CSS properties (`--sk-dag-hx`, `--sk-dag-hy` for
// the levels left to right, `--sk-dag-vx`, `--sk-dag-vy` for top to bottom): both are drawn and the sheet shows one, by the width of the tab's zone,
// with no listener. The small one (`mini`): the same boxes as plain marks, to sit in a trail. The state is a style by `data-state`, in one table (card-dag.css).
import type { CardDagBoxView } from "../../utils/dag";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ boxes: readonly CardDagBoxView[]; mini?: boolean; current?: string; last?: string }>();
const emit = defineEmits<{ open: [id: string]; focus: [id: string] }>();
const ORIENTS = ["h", "v"] as const;
const layouts = computed(() => ({ h: cardDagLayout(props.boxes, "h", props.mini), v: cardDagLayout(props.boxes, "v") }));
const links = computed(() => ({ h: cardDagLinks(props.boxes, layouts.value.h, "h"), v: cardDagLinks(props.boxes, layouts.value.v, "v") }));
const sheet = computed(() => ({
  "--sk-dag-hw": `${layouts.value.h.w}px`, "--sk-dag-hh": `${layouts.value.h.h}px`, "--sk-dag-vw": `${layouts.value.v.w}px`, "--sk-dag-vh": `${layouts.value.v.h}px`,
  "--sk-dag-kh": cardDagFit(zone.value, layouts.value.h.w), "--sk-dag-kv": cardDagFit(zone.value, layouts.value.v.w),
  "--sk-dag-hbw": `${layouts.value.h.W}px`, "--sk-dag-vbw": `${layouts.value.v.W}px`, "--sk-dag-bh": `${layouts.value.h.Ht}px`,
}));
const at = (b: CardDagBoxView, o: "h" | "v") => ({ [`--sk-dag-${o}x`]: `${layouts.value[o].pos[b.id]!.x}px`, [`--sk-dag-${o}y`]: `${layouts.value[o].pos[b.id]!.y}px` });
// A drawing wider than the zone is scaled down to fit it (`zoom`, by `--sk-dag-kh` and `--sk-dag-kv`, never below 60%): the zone is measured, and the sheet scrolls only past that.
const sheetEl = ref<HTMLElement>();
const zone = ref(0);
onMounted(() => {
  if (typeof ResizeObserver === "undefined" || !sheetEl.value) return;
  const watcher = new ResizeObserver(([e]) => { zone.value = Math.floor(e!.contentRect.width) - 2; });
  watcher.observe(sheetEl.value);
  onBeforeUnmount(() => watcher.disconnect());
});
const hot = (l: { from: string; to: string }) => !!props.last && (l.from === props.last || l.to === props.last);
const icon = (state: string) => (state === "done" ? "i-lucide-check" : state === "blocked" ? "i-lucide-lock" : state === "reopened" ? "i-lucide-rotate-ccw" : "");
</script>

<template>
  <svg v-if="mini" class="card-dag__mini-svg" :width="layouts.h.w" :height="layouts.h.h" :viewBox="`0 0 ${layouts.h.w} ${layouts.h.h}`" aria-hidden="true">
    <path v-for="l in links.h" :key="`${l.from}>${l.to}`" :d="l.d" />
    <rect v-for="b in boxes" :key="b.id" :x="layouts.h.pos[b.id]!.x" :y="layouts.h.pos[b.id]!.y" :width="layouts.h.W" :height="layouts.h.Ht" rx="2" :data-state="b.state" :data-current="b.id === current || undefined" />
  </svg>
  <div v-else ref="sheetEl" class="card-dag__sheet">
    <div class="card-dag__graph" :style="sheet" data-test="card-dag-graph">
      <svg v-for="o in ORIENTS" :key="o" class="card-dag__edges" :data-orient="o" aria-hidden="true">
        <path v-for="l in links[o]" :key="`${l.from}>${l.to}`" :d="l.d" :data-dashed="l.dashed || undefined" :data-done="l.done || undefined" :data-hot="hot(l) || undefined" />
      </svg>
      <button
        v-for="b in boxes" :key="b.id" type="button" class="card-dag__box" :style="{ ...at(b, 'h'), ...at(b, 'v') }" :data-state="b.state" :data-last="b.id === last || undefined" :data-live="b.live || undefined"
        :aria-label="t('card.dag.boxAria', { label: b.label, state: tongue.label(CARD_DAG_STATES[b.state]!), flags: cardDagAria(b, tongue), sub: b.sub })" :data-test="`card-dag-box-${b.id}`" @click="emit('open', b.id)" @focus="emit('focus', b.id)"
      >
        <span class="card-dag__top"><UIcon v-if="icon(b.state)" :name="icon(b.state)" class="icon-s" />{{ tongue.label(CARD_DAG_STATES[b.state]!) }}<CardDagFlags :box="b" /></span>
        <span class="card-dag__label">{{ b.label }}</span>
        <span v-if="b.bar.length" class="card-dag__bar" aria-hidden="true"><i v-for="(on, i) in b.bar" :key="i" :data-on="on || undefined" /></span>
        <span class="card-dag__sub" :data-live="b.live || undefined">{{ b.sub }}</span>
      </button>
    </div>
  </div>
</template>
