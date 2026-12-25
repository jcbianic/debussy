<script setup lang="ts">
// A card's tile among many: `whole` (its column's first, utils/near.ts `wholeAtOnce`) it is drawn so at once, else as its title until it comes near the screen, then whole for good. A board of 300 cards draws
// what one of 60 does. Its title is there all along: the page's search, a link, the keyboard find the card. What else a tile takes goes to it as it came.
import type { PlacedCard } from "../../utils/tile";
import type CardTile from "./CardTile.vue";

defineOptions({ inheritAttrs: false });
const props = withDefaults(defineProps<{ placed: PlacedCard; to: string; folded: boolean; whole?: boolean }>(), { whole: true });
const rest = useAttrs() as unknown as Omit<InstanceType<typeof CardTile>["$props"], "placed" | "to" | "folded">;
const root = ref<HTMLElement>();
const near = ref(props.whole);
let wait: (() => void) | undefined;
function draw() {
  const focused = !!root.value?.contains(document.activeElement);
  near.value = true;
  if (focused) void nextTick(() => at?.querySelector<HTMLElement>(".cardtile__title")?.focus({ preventScroll: true }));
}
let at: Element | null = null;   // the tile's element, whichever is drawn: its title keeps the focus from one to the other
const drawn = (tile: unknown) => { at = (tile as { $el?: Element } | null)?.$el ?? null; };
onMounted(() => { if (root.value) wait = whenNear(root.value, draw); });
onBeforeUnmount(() => wait?.());
</script>

<template>
  <BaseCardTile v-if="near" :ref="drawn" v-bind="rest" :placed="placed" :to="to" :folded="folded"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseCardTile>
  <article v-else ref="root" class="cardtile" data-far :data-activity="placed.activity.word" :data-provisional="placed.title_provisional || undefined" :data-folded="folded || undefined" data-test="board-card">
    <a :href="to" class="cardtile__title">{{ placed.card.title }}</a>
  </article>
</template>
