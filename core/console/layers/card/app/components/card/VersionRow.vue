<script setup lang="ts">
// The versions of a type as a row of chips, the newest on the left: a number, a short time, a dot for what is said of the version (a
// decision taken, or awaited) and « nouvelle » on a version that arrived while reading, else « dernière » on the newest. The one shown is the one selected; a click, or the arrows in the row,
// choose another (→ the older neighbour, ← the newer, Home the newest, End the oldest: no wrap, the focus follows). It knows nothing of the address: it says which version is asked for.
import type { CardShelf } from "../../utils/cards";

const props = defineProps<{ shelf: CardShelf; shown: number; fresh?: readonly number[] }>();
const emit = defineEmits<{ show: [n: number] }>();

const STATES = { ok: "validée", bad: "refusée", awaited: "décision attendue" } as const;
const chips = computed(() => [...props.shelf.versions].reverse().map((v) => {
  const state = cardVersionState(props.shelf, v);
  const time = shortTime(v.deposits[0]?.at);
  return { n: v.n, time, state, fresh: !!props.fresh?.includes(v.n), label: `Version ${v.n}, ${time}${state ? `, ${STATES[state]}` : ""}` };
}));
const root = ref<HTMLElement | null>(null);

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
  <div ref="root" class="card-version-row" role="tablist" aria-label="Versions" data-test="card-version-row">
    <button
      v-for="(c, i) in chips" :key="c.n" type="button" role="tab" class="card-version-chip" :aria-selected="c.n === shown" :tabindex="c.n === shown ? 0 : -1"
      :aria-label="c.label" :data-test="`card-version-tab-${c.n}`" @click="emit('show', c.n)" @keydown="onKey($event, i)"
    >
      <span v-if="c.state" class="card-version-chip__dot" :data-state="c.state" />
      <b>v{{ c.n }}</b>
      <span class="card-version-chip__time">{{ c.time }}</span>
      <span v-if="c.fresh" class="card-version-chip__new">nouvelle</span>
      <span v-else-if="i === 0" class="card-version-chip__latest">dernière</span>
    </button>
  </div>
</template>
