<script setup lang="ts">
// A session's tree as a whole, drawn from what the gateway read (`tree`): the sequence of its messages and, beside it, the chosen link
// word for word, the pair chosen being the page's to hold (a bottom sheet on a narrow screen, closed by × or Escape; `inline`: under the sequence instead, for a tree drawn inside another page's panel). It holds what is chosen and measures its own width; it reads
// and acts on nothing. A click on a session's column asks the page to inspect it (`enter`): the page fills the `inspector` slot, which takes the link's place until a link is chosen or Escape (`leave`). The session's page draws it, and so does any page that has a tree to show.
import type { Tree } from "../../utils/sessionTree";
const { zone } = useFormat();

const props = defineProps<{ tree: Tree; clock: () => number; inline?: boolean; inspected?: string | null }>();   // `clock`: the page's getter, read in the computeds (a tick redraws the tree, not the page that holds it)
const emit = defineEmits<{ enter: [session: string]; leave: [] }>();
const tongue = useTongue();
const el = ref<HTMLElement | null>(null);
const width = ref(0);
let sizer: ResizeObserver | undefined;
watch(el, (e) => {
  sizer?.disconnect();
  if (!e) return;
  sizer = new ResizeObserver(([entry]) => { if (entry) width.value = Math.round(entry.contentRect.width); });
  sizer.observe(e);
}, { flush: "post" });
onBeforeUnmount(() => sizer?.disconnect());

const pairs = computed(() => buildPairs(props.tree));
const layout = computed(() => sequence(props.tree, pairs.value, zone.value, props.clock(), sequenceWidth(width.value) || undefined, tongue.value));
const shown = computed(() => props.tree.sessions.length > 1);
const narrow = computed(() => width.value < BESIDE_MIN);
/** The link chosen, by its index among `pairs` (null: none): the page may hold it (`v-model:pair`), else it is the first one, as ever. */
const pair = defineModel<number | null>("pair", { default: 0 });
const item = ref<string | null>(null);
const sheet = ref(false);
const panel = computed(() => (pair.value === null ? null : pairView(props.tree, pairs.value, pair.value, zone.value, props.clock(), tongue.value)));
const select = (p: number, id: string) => { pair.value = p; item.value = id; sheet.value = true; if (props.inspected) emit("leave"); };
const close = () => { sheet.value = false; emit("leave"); };
const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
const step = (by: number) => { if (pairs.value.length) { pair.value = ((pair.value ?? 0) + by + pairs.value.length) % pairs.value.length; item.value = null; } };
/** `pairs`: the links of the tree; `step`: the next or the previous one (the page's commands). */
defineExpose({ pairs, step });
</script>

<template>
  <div ref="el" class="tree" :data-narrow="narrow || undefined" :data-inline="inline || undefined" :data-open="sheet || undefined" data-test="tree">
    <SessionSequence :layout="layout" :pair="pair" :item="item" @select="select" @enter="emit('enter', $event)" />
    <slot v-if="inspected" name="inspector" />
    <SessionLinkPanel v-else-if="panel" :view="panel" :item="item" @step="step" @close="close" />
  </div>
  <BaseEmpty v-if="!shown" data-test="tree-empty">{{ $t('session.tree.empty') }}</BaseEmpty>
</template>
