<script setup lang="ts">
const props = withDefaults(defineProps<{ railLabel?: string; head?: "line" | "card"; needs?: number; focus?: boolean; wide?: boolean; railWide?: boolean; move?: "forward" | "back"; keepTools?: boolean }>(), { railLabel: undefined, head: undefined, needs: undefined, move: undefined, focus: undefined });   // `focus` absent is not false: a boolean prop would be cast to it
const emit = defineEmits<{ arrived: [] }>();
const { t } = useI18n();
const railName = computed(() => props.railLabel ?? t("shell.rail.details"));
const slots = useSlots();
const kept = props.move && slots.rail ? useAside().squeezed.value : undefined;   // a page that arrives by `move` (a walk, ‹ ›) keeps the fold of the one it replaces: read before the claim clears it
// `wide`: the page's room is taken from the sidebar, folded when the page arrives and left so when it goes, never remembered. `railWide`: the same, once the rail is a column (under 1100 px it is a panel).
const aside = slots.rail ? useAsideClaim(props.focus === undefined ? props.needs : 0) : null;   // `focus` wins over `needs`: then the room is not guessed
usePageThere();
const mounted = ref(false);   // the layout is drawn before the page's setup runs: `railWide` folds the sidebar once mounted, so the payload never contradicts what the server drew
useSidebarClaim(() => !!props.wide || (!!aside && !!props.railWide && mounted.value && !aside.narrow.value));
const root = ref<HTMLElement>();
const moving = ref(props.move);
let mover: ReturnType<typeof setTimeout> | undefined;
let fitter: ResizeObserver | undefined;
let tight: boolean | null = null;   // the last fit (unknown once the need changes, so the next fit always writes): the fold for room follows a change of room, not every resize
// `needs`: the width the page's content needs (a board's columns): when the rail's column would leave it less, the rail folds into its gutter
// for this page (`squeezed`), never remembered; the Director's unfold wins until the room changes.
const fit = () => {
  if (!aside || !root.value || props.focus !== undefined) return;   // `focus` wins over `needs`, and the page that leaves must not write the fold of the one that comes
  if (!props.needs) { if (tight) { tight = null; aside.squeezed.value = false; } return; }   // a `needs` that leaves gives the rail back
  const style = getComputedStyle(root.value);
  const squeezed = railSqueezed(root.value.clientWidth, (parseFloat(style.paddingLeft) || 0) + (parseFloat(style.paddingRight) || 0), props.needs, !!props.railWide);
  if (squeezed !== tight) { tight = squeezed; aside.squeezed.value = squeezed; }
};
watch(() => props.needs, () => { if (props.needs) tight = null; fit(); });
watch(() => props.railWide, () => { tight = null; fit(); });   // the column's width changed, the root's did not: no resize to wait for
if (aside && kept !== undefined) aside.squeezed.value = kept;   // `move`: the fold of the previous page, not the `focus` of this one; the `watch` below applies the changes that follow
else if (aside && props.focus !== undefined) aside.squeezed.value = props.focus;   // after the claim, which clears it
else if (aside && props.needs) tight = aside.squeezed.value;   // what the claim guessed from the window's width is the last fit: a `needs` that leaves gives the rail back
watch(() => props.focus, (f) => { if (aside) aside.squeezed.value = f ?? false; });
const card = props.head === "card";   // a header that stays a card: never compact, never stuck, it scrolls away with the page's top
const BAR = 52;  // the shell's bar (`--sk-bar-h`, topbar.css)
const sentinel = ref<HTMLElement>();
const header = ref<{ $el: HTMLElement }>();
const line = props.head === "line";
const compact = ref(line);
let watcher: IntersectionObserver | undefined;
const headBottom = ref(0);
provide(HEAD_BOTTOM, headBottom);
let sizer: ResizeObserver | undefined;
const measure = () => {
  const el = header.value?.$el;
  if (el) headBottom.value = card ? BAR : Math.ceil((parseFloat(getComputedStyle(el).top) || 0) + el.offsetHeight);
};
watch(compact, () => nextTick(measure));
onMounted(() => {
  mounted.value = true;
  if (moving.value) mover = setTimeout(() => { moving.value = undefined; emit("arrived"); }, moveMs());
  if (aside && typeof ResizeObserver !== "undefined" && root.value) { fitter = new ResizeObserver(fit); fitter.observe(root.value); }
  if (header.value?.$el && typeof ResizeObserver !== "undefined") {
    sizer = new ResizeObserver(measure);
    sizer.observe(header.value.$el);
  }
  measure();
  if (line || card || !sentinel.value || typeof IntersectionObserver === "undefined") return;
  // The sentinel stays out of view if the scroll the document keeps once shorter (the header's whole height off, at most) is past where it leaves.
  const room = (bottom: number) => document.documentElement.scrollHeight - (header.value?.$el.offsetHeight ?? 0) - window.innerHeight > bottom + window.scrollY - BAR;
  watcher = new IntersectionObserver(() => {
    const { bottom } = sentinel.value!.getBoundingClientRect();   // where it is now: the entry says where it was a frame ago, and the page may be back at its top since (`focusSearch`)
    compact.value = bottom < BAR && (compact.value || room(bottom));
  }, { rootMargin: `-${BAR}px 0px 0px 0px` });
  watcher.observe(sentinel.value);
});
onBeforeUnmount(() => { clearTimeout(mover); watcher?.disconnect(); sizer?.disconnect(); fitter?.disconnect(); });
</script>

<template>
  <div ref="root" class="page" :data-rail="aside ? '' : undefined" :data-folded="(aside && asideFolded(aside)) || undefined" :data-rail-wide="(aside && props.railWide) || undefined" :data-focus="(aside && props.focus !== undefined && aside.squeezed.value) || undefined" :data-compact="compact || undefined" :data-head="head" :data-move="moving" :inert="moving ? true : undefined">
    <div class="page__main" :inert="aside?.open.value || undefined">
      <template v-if="$slots.title">
        <div v-if="!line && !card" ref="sentinel" class="page__sentinel" aria-hidden="true" />
        <BasePageHeader ref="header" :keep-tools="keepTools" :data-tight="compact || undefined">
          <template #title><slot name="title" /></template>
          <template #meta><slot name="meta" /></template>
          <template #description><slot name="description" /></template>
          <template #actions><slot name="actions" /></template>
          <template v-if="$slots.tools" #tools><slot name="tools" /></template>
        </BasePageHeader>
      </template>
      <slot />
    </div>
    <template v-if="aside">
      <div v-if="aside.open.value" class="page__scrim" aria-hidden="true" @click="aside.open.value = false" />
      <AppPageRail :label="railName"><slot name="rail" /></AppPageRail>
    </template>
  </div>
</template>
