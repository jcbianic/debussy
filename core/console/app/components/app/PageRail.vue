<script setup lang="ts">
// A page's rail, drawn by AppPage alone: its head (its button alone: the panel's cross at narrow width, above it the one that
// folds it into a gutter and unfolds it; its label names the aside, and is drawn only as a panel's title, at narrow width), its gutter (an icon per section, BaseFold, which declares itself to it, with its flag or its alert count and its full name),
// then its content. A click on an icon opens its section alone in a popover beside the gutter (`popover="manual"`, in the top layer, out of the rail's overflow); the rail stays folded, only its head's button unfolds it. The
// section's body is moved there by BaseFold, not copied. Every rail has this grammar with nothing to wire; the decisions are rail.ts's (`toggle`, `railEscapes`, `railOutside`, `railRefocus`, `railPlace`).
defineProps<{ label: string }>();
const aside = useAside();
const route = useRoute();
const rail = provideRailSections();
const { sections, peek } = rail;
const popover = useTemplateRef<HTMLElement>("popover");
const nav = useTemplateRef<HTMLElement>("nav");
const icons = () => [...(nav.value?.querySelectorAll<HTMLElement>(".page__icon") ?? [])];
const index = computed(() => (peek.value ? sections.value.indexOf(peek.value) : -1));

// The popover, shown in the top layer when a section is in it (`showPopover` is the browser's: left out where there is none), placed at its icon.
function place() {
  const pop = popover.value, icon = icons()[index.value];
  if (!pop || !icon) return;
  const at = icon.getBoundingClientRect();
  pop.style.maxHeight = `${Math.max(0, innerHeight - 24)}px`;
  const { left, top } = railPlace(at, { width: pop.offsetWidth || 320, height: pop.offsetHeight }, { width: innerWidth, height: innerHeight });
  pop.style.left = `${left}px`;
  pop.style.top = `${top}px`;
}
watch(peek, async (now) => {
  const pop = popover.value;
  if (!pop) return;
  if (!now) { if (pop.matches(":popover-open")) pop.hidePopover?.(); return; }
  await nextTick();
  if (!pop.matches(":popover-open")) pop.showPopover?.();
  place();
  pop.querySelector<HTMLElement>(".page__peek-title")?.focus();   // Tab goes on into the section
}, { flush: "post" });
onMounted(() => { rail.into.value = popover.value?.querySelector<HTMLElement>(".page__peek-body") ?? null; });

// Closed by the cross, the same icon, Escape, a press outside, a navigation, the unfolding or the narrow width; the focus goes back to the icon unless a press outside took it elsewhere.
async function close() {
  if (!peek.value) return;
  const at = index.value, back = railRefocus(document.activeElement, popover.value, document.body);
  rail.close();
  if (back) { await nextTick(); icons()[at]?.focus(); }
}
function toggle(section: RailSection) { if (peek.value === section) close(); else rail.toggle(section); }
const keydown = (e: KeyboardEvent) => { if (peek.value && railEscapes(e)) close(); };
const pointerdown = (e: PointerEvent) => { if (peek.value && railOutside(e.target as Node, popover.value, nav.value)) close(); };
onMounted(() => {
  document.addEventListener("keydown", keydown);
  document.addEventListener("pointerdown", pointerdown);
  window.addEventListener("resize", place);
  window.addEventListener("scroll", place, true);
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", keydown);
  document.removeEventListener("pointerdown", pointerdown);
  window.removeEventListener("resize", place);
  window.removeEventListener("scroll", place, true);
});
watch(() => route.fullPath, close);
watch(() => [aside.folded.value, aside.squeezed.value, aside.narrow.value] as const, ([folded, squeezed, narrow]) => { if (narrow || !(folded || squeezed)) close(); });

// A page's request (`asideShow`): the rail answers by its own state; under 1100 px the panel opens, in a column the section comes into view.
watch(() => aside.show.value, async (ask) => {
  if (!ask) return;
  aside.show.value = null;
  const how = rail.show(ask.name, { narrow: aside.narrow.value, folded: asideFolded(aside) });
  if (how === "panel") aside.open.value = true;
  if (how === "panel" || how === "open") { await nextTick(); rail.sections.value.find((s) => s.name === ask.name)?.el.value?.scrollIntoView?.({ block: "nearest" }); }
});

// ↑/↓ go from icon to icon, round: the nav's own keys, not shortcuts (Tab leaves the gutter). An open popover follows.
function step(e: KeyboardEvent) {
  const all = icons();
  const to = railStep(e.key, all.indexOf(document.activeElement as HTMLElement), all.length);
  if (to < 0 || !all.length) return;
  e.preventDefault();
  all[to]!.focus();
  if (peek.value && sections.value[to] && sections.value[to] !== peek.value) rail.toggle(sections.value[to]!);
}
</script>

<template>
  <aside id="page-rail" class="page__rail" :data-drawer="aside.open.value || undefined" :role="aside.narrow.value ? 'dialog' : undefined"
         :aria-modal="aside.narrow.value && aside.open.value ? 'true' : undefined" :aria-label="label" data-test="page-rail">
    <div class="page__rail-head">
      <b v-if="aside.narrow.value" class="page__rail-title">{{ label }}</b>
      <button v-if="aside.narrow.value" type="button" class="page__close" :aria-label="$t('shell.rail.closePanel')" @click="aside.open.value = false"><UIcon name="i-lucide-x" class="icon-l" /></button>
      <button v-else type="button" class="page__close" :aria-label="asideFolded(aside) ? $t('shell.rail.unfoldPanel') : $t('shell.rail.foldPanel')" aria-controls="page-rail"
              :aria-expanded="!asideFolded(aside)" data-test="aside-fold" @click="asideToggle(aside)">
        <UIcon :name="asideFolded(aside) ? 'i-lucide-panel-right-open' : 'i-lucide-panel-right-close'" class="icon-l" />
      </button>
    </div>
    <nav v-if="!aside.narrow.value" ref="nav" class="page__gutter" :aria-label="$t('shell.rail.sections', { label })" data-test="rail-gutter" @keydown="step">
      <UTooltip v-for="s in sections" :key="s.title" :text="s.title" :disabled="peek === s" :content="{ side: 'left' }">
        <button type="button" class="page__close page__icon" :data-active="peek === s || undefined" :aria-label="railName(s)" aria-haspopup="dialog" :aria-expanded="peek === s"
                aria-controls="page-rail-peek" @click="toggle(s)">
          <UIcon :name="s.icon" class="icon-l" />
          <i v-if="s.flag" class="page__dot" :data-kind="s.flag.kind" aria-hidden="true" />
          <b v-else-if="s.alert" class="page__tally" aria-hidden="true">{{ s.alert.count }}</b>
        </button>
      </UTooltip>
    </nav>
    <div id="page-rail-peek" ref="popover" class="page__peek" popover="manual" role="dialog" aria-labelledby="page-rail-peek-title" data-test="rail-peek">
      <div class="page__peek-head">
        <UIcon v-if="peek" :name="peek.icon" class="icon-s page__peek-icon" />
        <span id="page-rail-peek-title" class="page__peek-title" tabindex="-1">{{ peek?.title }}</span>
        <span v-if="peek?.flag" class="fold__flag" :data-kind="peek.flag.kind">{{ peek.flag.label }}</span>
        <button type="button" class="page__close" :aria-label="$t('shell.rail.closePeek')" data-test="rail-peek-close" @click="close"><UIcon name="i-lucide-x" class="icon-s" /></button>
      </div>
      <div class="page__peek-body" />
    </div>
    <slot />
  </aside>
</template>
