<script setup lang="ts">
// The frame of every page, the grammar the bricks share: the page fills slots, the shell does the rest. `title`, `meta`, `description` and `actions` make
// the header (the description is out of sight in the compact one, like the meta; `tools`, optional, is a second level under the first, which the compact one drops too); the default slot, the content, across the column's whole width. `rail`, when given: a rail on the right that starts at the
// very top; its button folds it into a gutter that keeps that button and an icon per section (each opens its section alone in a popover, the rail staying folded), and unfolds it (the fold holds for every
// page, the shell remembers it); under 1100 px a panel that slides in from the right, opened by the header's button and closed by its
// cross, the scrim, Escape or a navigation. `wide`: the page needs the sidebar's width (the card's three columns): the sidebar is folded when the page arrives and left so when it goes, never remembered: the Director alone unfolds it. `railLabel` names the rail and titles it; `needs`, the width its content needs (a board's columns): with less room beside the rail's column, the rail folds into its gutter for this page, never remembered; it is decided at the first draw, the server's too, from the window's width that the layout keeps in a cookie (`useAsideClaim`), and the page's own measure corrects it once mounted. The page has nothing to wire: the frame declares its
// rail to the shell (useAsideClaim), the layout holds its behaviour (useAsideDrawer), AppPageRail draws it, and its sections (BaseFold)
// declare themselves to it. The rail is there or not from the frame's creation; unfolded it is a column of the page, no box: a rule on its left from the bar to the foot, its head on the header's line. The header keeps under the shell's bar (52 px) and,
// once the page has scrolled past where it began, turns compact (`data-compact`: its title on one line, its meta away, its actions
// kept, the look is the CSS's): a sentinel above it, watched by an observer, so that nothing listens to the scroll. Compact makes the
// header, so the document, shorter: where the scroll the page has left, less the header's height, would bring the sentinel back into view,
// the browser would clamp the scroll, the header flip again and so for ever; such a page stays as it is.
// `head="line"`: a page whose header is a line from its first render and stays so (the card's): `data-compact` from the mount, so every compact
// rule and `.page-dock` apply as they are, no sentinel and no observer; `data-head="line"` carries the differences alone (page.css): its meta in
// view beside the title, its actions never scrolled aside (the page degrades them itself, by a container query on the header), the header
// against the bar with no margin above it.
// `head="card"`: a page whose header stays the full card (title, meta, description, actions) wherever the page is scrolled: never compact, not sticky (`data-head="card"`, page.css), no sentinel nor observer; what docks beside the content docks under the bar.
// `keepTools`: the compact header keeps its `tools` (not the description): the Library's bar of views stays under the title as the page scrolls.
// `focus`: the mode of a page (not the keyboard's focus): it gives its content the whole width. The rail is a gutter from the first render, the server's included, and the root carries `data-focus`, the one hook the page's CSS reads (a card sets its artifact bar and panel by it; its course stays in the rail, folded or not). The Director's unfold (`f` by `asideFocus`, the gutter by `asideToggle`) holds while `focus` keeps its value and falls when it changes or the page does; `false` keeps the rail, `undefined` too. It wins over `needs`; with no rail it is ignored (ADR 0104, D1). A page that arrives by `move` takes the fold of the one it replaces instead of its own `focus` at the start (card 532: the walk's arrows do not jump); its later changes apply.
// `railWide`: the page's rail is for reading long (the Plan's conversation): the root carries `data-rail-wide` from the first render, the server's included, and page.css gives the column, the popover and the panel one width, 480 px instead of 320; the fold for room counts it, and the sidebar is folded for it when the rail becomes a column (once mounted, never remembered, left folded when it stops: the Director alone unfolds it). The shell holds the numbers, the page only says why. Ignored with no rail (ADR 0104, D1).
// `move`: the page arrives from another page of the same kind (a card from a card), read once at the creation like the rail: its header and
// content enter by the side it says (`data-move` on the root, which page.css moves; the rail only fades in), the page is `inert` while it moves
// (no sign: a click never lands on what is leaving) and, once `--sk-move` has run (`moveMs`), it says `arrived`.
const props = withDefaults(defineProps<{ railLabel?: string; head?: "line" | "card"; needs?: number; focus?: boolean; wide?: boolean; railWide?: boolean; move?: "forward" | "back"; keepTools?: boolean }>(), { railLabel: undefined, head: undefined, needs: undefined, move: undefined, focus: undefined });   // `focus` absent is not false: a boolean prop would be cast to it
const emit = defineEmits<{ arrived: [] }>();
const { t } = useI18n();
const railName = computed(() => props.railLabel ?? t("shell.rail.details"));
const slots = useSlots();
const kept = props.move && slots.rail ? useAside().squeezed.value : undefined;   // a page that arrives by `move` (a walk, ‹ ›) keeps the fold of the one it replaces: read before the claim clears it
const aside = slots.rail ? useAsideClaim(props.focus === undefined ? props.needs : 0) : null;   // `focus` wins over `needs`: then the room is not guessed
const mounted = ref(false);   // the layout is drawn before the page's setup runs: `railWide` folds the sidebar once mounted, so the payload never contradicts what the server drew
// `wide`: the page's room is taken from the sidebar, folded when the page arrives and left so when it goes, never remembered. `railWide`: the same, once the rail is a column (under 1100 px it is a panel).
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
if (import.meta.client) {   // TEMP-566
  const w = window as unknown as { __sq?: unknown[][] }, id = Math.random().toString(36).slice(2, 6), at = () => Math.round(performance.now());   // TEMP-566
  w.__sq ??= [];   // TEMP-566
  w.__sq.push([at(), id, "setup", location.pathname, "move=" + String(props.move), "kept=" + String(kept), "focus=" + String(props.focus), "sq=" + String(aside?.squeezed.value)]);   // TEMP-566
  if (aside) watch(() => aside.squeezed.value, (v) => w.__sq!.push([at(), id, "sq->", String(v), "focus=" + String(props.focus), location.pathname]));   // TEMP-566
  watch(() => props.focus, (f) => w.__sq!.push([at(), id, "focus->", String(f), location.pathname]));   // TEMP-566
  onBeforeUnmount(() => w.__sq!.push([at(), id, "unmount", location.pathname]));   // TEMP-566
}   // TEMP-566
const card = props.head === "card";   // a header that stays a card: never compact, never stuck, it scrolls away with the page's top
const BAR = 52;  // the shell's bar (`--sk-bar-h`, topbar.css)
const sentinel = ref<HTMLElement>();
const header = ref<{ $el: HTMLElement }>();
const line = props.head === "line";
const compact = ref(line);
let watcher: IntersectionObserver | undefined;
// Where the header's foot is while it sticks (its docking height, then its own, which changes when it turns compact or its content wraps): what a panel
// that sticks beside the content docks under, `--sk-head-bottom`, whatever state the header is in.
const headBottom = ref(0);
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
  const room = () => document.documentElement.scrollHeight - (header.value?.$el.offsetHeight ?? 0) - window.innerHeight > sentinel.value!.getBoundingClientRect().bottom + window.scrollY - BAR;
  watcher = new IntersectionObserver(([e]) => {
    const past = !!e && !e.isIntersecting && e.boundingClientRect.bottom < BAR;
    compact.value = past && (compact.value || room());
  }, { rootMargin: `-${BAR}px 0px 0px 0px` });
  watcher.observe(sentinel.value);
});
onBeforeUnmount(() => { clearTimeout(mover); watcher?.disconnect(); sizer?.disconnect(); fitter?.disconnect(); });
</script>

<template>
  <div ref="root" class="page" :data-rail="aside ? '' : undefined" :data-folded="(aside && asideFolded(aside)) || undefined" :data-rail-wide="(aside && props.railWide) || undefined" :data-focus="(aside && props.focus !== undefined && aside.squeezed.value) || undefined" :data-compact="compact || undefined" :data-head="head" :data-move="moving" :inert="moving ? true : undefined" :style="headBottom ? { '--sk-head-bottom': `${headBottom}px` } : undefined">
    <div class="page__main" :inert="aside?.open.value || undefined">
      <template v-if="$slots.title">
        <div v-if="!line && !card" ref="sentinel" class="page__sentinel" aria-hidden="true" />
        <BasePageHeader ref="header" :keep-tools="keepTools">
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
