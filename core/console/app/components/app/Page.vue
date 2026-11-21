<script setup lang="ts">
// The frame of every page, the grammar the bricks share: the page fills slots, the shell does the rest. `title`, `meta`, `description` and `actions` make
// the header (the description is out of sight in the compact one, like the meta; `tools`, optional, is a second level under the first, which the compact one drops too); the default slot, the content, across the column's whole width. `rail`, when given: a rail on the right that starts at the
// very top; its button folds it into a gutter that keeps that button and an icon per section, and unfolds it (the fold holds for every
// page, the shell remembers it); under 1100 px a panel that slides in from the right, opened by the header's button and closed by its
// cross, the scrim, Escape or a navigation. `railLabel` names the rail and titles it; `needs`, the width its content needs (a board's columns): with less room beside the rail's column, the rail folds into its gutter for this page, never remembered. The page has nothing to wire: the frame declares its
// rail to the shell (useAsideClaim), the layout holds its behaviour (useAsideDrawer), AppPageRail draws it, and its sections (BaseFold)
// declare themselves to it. The rail is there or not from the frame's creation. The header keeps under the shell's bar (52 px) and,
// once the page has scrolled past where it began, turns compact (`data-compact`: its title on one line, its meta away, its actions
// kept, the look is the CSS's): a sentinel above it, watched by an observer, so that nothing listens to the scroll. Compact makes the
// header, so the document, shorter: where the scroll the page has left, less the header's height, would bring the sentinel back into view,
// the browser would clamp the scroll, the header flip again and so for ever; such a page stays as it is.
const props = withDefaults(defineProps<{ railLabel?: string; needs?: number }>(), { railLabel: undefined, needs: 0 });
const { t } = useI18n();
const railName = computed(() => props.railLabel ?? t("shell.rail.details"));
const slots = useSlots();
const aside = slots.rail ? useAsideClaim() : null;
const root = ref<HTMLElement>();
let fitter: ResizeObserver | undefined;
let tight = false;   // the last fit: the fold for room follows a change of room, not every resize
// `needs`: the width the page's content needs (a board's columns): when the rail's column would leave it less, the rail folds into its gutter
// for this page (`squeezed`), never remembered; the Director's unfold wins until the room changes.
const fit = () => {
  if (!aside || !props.needs || !root.value) return;
  const style = getComputedStyle(root.value);
  const squeezed = railSqueezed(root.value.clientWidth, (parseFloat(style.paddingLeft) || 0) + (parseFloat(style.paddingRight) || 0), props.needs);
  if (squeezed !== tight) { tight = squeezed; aside.squeezed.value = squeezed; }
};
watch(() => props.needs, () => { tight = false; fit(); });
const BAR = 52;  // the shell's bar (`--sk-bar-h`, topbar.css)
const sentinel = ref<HTMLElement>();
const head = ref<{ $el: HTMLElement }>();
const compact = ref(false);
let watcher: IntersectionObserver | undefined;
// Where the header's foot is while it sticks (its docking height, then its own, which changes when it turns compact or its content wraps): what a panel
// that sticks beside the content docks under, `--sk-head-bottom`, whatever state the header is in.
const headBottom = ref(0);
let sizer: ResizeObserver | undefined;
const measure = () => {
  const el = head.value?.$el;
  if (el) headBottom.value = Math.ceil((parseFloat(getComputedStyle(el).top) || 0) + el.offsetHeight);
};
watch(compact, () => nextTick(measure));
onMounted(() => {
  if (aside && props.needs && typeof ResizeObserver !== "undefined" && root.value) { fitter = new ResizeObserver(fit); fitter.observe(root.value); }
  if (head.value?.$el && typeof ResizeObserver !== "undefined") {
    sizer = new ResizeObserver(measure);
    sizer.observe(head.value.$el);
  }
  measure();
  if (!sentinel.value || typeof IntersectionObserver === "undefined") return;
  // The sentinel stays out of view if the scroll the document keeps once shorter (the header's whole height off, at most) is past where it leaves.
  const room = () => document.documentElement.scrollHeight - (head.value?.$el.offsetHeight ?? 0) - window.innerHeight > sentinel.value!.getBoundingClientRect().bottom + window.scrollY - BAR;
  watcher = new IntersectionObserver(([e]) => {
    const past = !!e && !e.isIntersecting && e.boundingClientRect.bottom < BAR;
    compact.value = past && (compact.value || room());
  }, { rootMargin: `-${BAR}px 0px 0px 0px` });
  watcher.observe(sentinel.value);
});
onBeforeUnmount(() => { watcher?.disconnect(); sizer?.disconnect(); fitter?.disconnect(); });
</script>

<template>
  <div ref="root" class="page" :data-rail="aside ? '' : undefined" :data-folded="(aside && asideFolded(aside)) || undefined" :data-compact="compact || undefined" :style="headBottom ? { '--sk-head-bottom': `${headBottom}px` } : undefined">
    <div class="page__main" :inert="aside?.open.value || undefined">
      <template v-if="$slots.title">
        <div ref="sentinel" class="page__sentinel" aria-hidden="true" />
        <BasePageHeader ref="head">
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
