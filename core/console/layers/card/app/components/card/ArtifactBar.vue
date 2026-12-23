<script setup lang="ts">
// Tab strip of the artifacts, under the stage they belong to. The strip alone scrolls; what only the page knows arrives by the `tools` and `end` slots.
import { type CardDetail, CARD_TALK_TAB } from "../../utils/cards.ts";
import type { ScrollEdges } from "~/utils/scroll";

const props = withDefaults(defineProps<{ detail: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract" | "demands" | "handler" | "for_reader" | "card">>; tab: string; stage?: string; tools?: readonly string[]}>(), { tools: () => [], stage: undefined });
const emit = defineEmits<{ tab: [tab: string] }>();
const { t } = useI18n();
const bar = computed(() => cardArtifactBar(props.detail, props.tab, props.stage));
const named = computed(() => props.detail.course.find((g) => g.stage === props.stage)?.label ?? "");
const tongue = useTongue();
const other = computed(() => (props.detail.for_reader === false ? props.detail.card?.director_name : ""));   // the Director it waits for, when they are not its reader
const tabs = useTemplateRef<HTMLElement>("tabs");
const shown = computed(() => [...bar.value.groups.flatMap((g) => g.tabs.map((x) => x.tab)), ...props.tools]);
const entry = computed(() => (shown.value.includes(props.tab) ? props.tab : shown.value[0] ?? ""));
const stop = (x: string) => entry.value === x;
const onKey = (e: KeyboardEvent) => cardRoveFocus(e, ["ArrowLeft", "ArrowRight"]);
/** The strip alone scrolls: `scrollIntoView` would scroll the window too, under the Director's pointer. */
const show = () => {
  const strip = tabs.value, tab = strip?.querySelector<HTMLElement>("[aria-selected=true]");
  if (!strip || !tab) return;
  const at = strip.getBoundingClientRect(), it = tab.getBoundingClientRect();
  if (it.right > at.right) strip.scrollLeft += it.right - at.right;
  else if (it.left < at.left) strip.scrollLeft -= at.left - it.left;
};
/** What the strip hides, and on which side: an arrow stands where tabs are left to see. */
const edges = ref<ScrollEdges>();
const measure = () => { if (tabs.value) edges.value = scrollEdges(tabs.value); };
const slide = (dir: 1 | -1) => tabs.value?.scrollBy({ left: dir * tabs.value.clientWidth * 0.8, behavior: "smooth" });
onMounted(() => {
  show();
  measure();
  if (typeof ResizeObserver === "undefined" || !tabs.value) return;
  const watching = new ResizeObserver(measure);
  watching.observe(tabs.value);
  onBeforeUnmount(() => watching.disconnect());
});
watch(() => props.tab, () => { show(); measure(); }, { flush: "post" });
watch(shown, () => nextTick(measure));
</script>

<template>
  <nav class="card-artifact-bar" :aria-label="stage === undefined ? t('card.bar.label') : t('card.bar.stageTabs', { stage: named })" data-test="card-artifact-bar">
    <div class="card-artifact-bar__main">
      <div class="card-artifact-bar__lead">
        <UButton :label="t('card.tabs.talk')" :title="t('card.tabs.talkTitle')" icon="i-lucide-messages-square" size="xs" color="neutral" :variant="tab === CARD_TALK_TAB ? 'solid' : 'outline'" :aria-pressed="tab === CARD_TALK_TAB" data-test="card-bar-talk" :data-tab="CARD_TALK_TAB" @click="emit('tab', CARD_TALK_TAB)" />
        <SessionLink v-if="detail.handler" :session="detail.handler" class="card-artifact-bar__session" data-test="card-course-session" />
        <small v-else class="card-artifact-bar__session" data-test="card-course-no-session">{{ t("card.course.noSession") }}</small>
      </div>
      <div class="card-artifact-bar__strip">
      <button v-if="edges === 'start' || edges === 'both'" type="button" class="card-artifact-bar__more" data-side="start" tabindex="-1" :aria-label="t('card.bar.before')" :title="t('card.bar.before')" data-test="card-bar-before" @click="slide(-1)"><UIcon name="i-lucide-chevron-left" /></button>
      <div ref="tabs" class="card-artifact-bar__tabs" role="tablist" :data-fade="edges" data-test="card-bar-tabs" @keydown="onKey" @scroll.passive="measure">
        <template v-for="g in bar.groups" :key="g.key">
          <span v-if="g.stage && stage === undefined" class="card-artifact-bar__stage" role="presentation" data-test="card-bar-stage">{{ g.stage }}</span>
          <button
            v-for="x in g.tabs" :id="`card-tab-${x.tab}`" :key="x.tab" type="button" role="tab" class="card-artifact-bar__tab" :aria-selected="tab === x.tab" :tabindex="stop(x.tab) ? 0 : -1"
            :data-tab="x.tab" :title="x.awaits ? (other ? t('card.bar.awaitsOther', { name: other }) : t('card.bar.awaits')) : undefined" :data-test="`card-tab-${x.tab}`" @click="emit('tab', x.tab)"
          >{{ x.label || t("card.tabs.diff") }}<span v-if="cardDemandMark(detail.demands ?? [], x.tab, tongue)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :title="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :data-missing="detail.demands?.some((d) => d.type === x.tab && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span><i v-if="x.awaits" class="card-artifact-bar__dot" :data-theirs="other ? '' : undefined" aria-hidden="true" /><span v-if="x.awaits" class="sr-only" data-test="card-bar-awaits">{{ other ? t("card.bar.awaitsOther", { name: other }) : t("card.bar.awaits") }}</span></button>
        </template>
        <span v-if="stage !== undefined && !bar.groups.some((g) => g.key)" class="card-artifact-bar__none" data-test="card-bar-none">{{ t("card.bar.none", { stage: named }) }}</span>
        <slot name="tools" :stop="stop" />
      </div>
      <button v-if="edges === 'end' || edges === 'both'" type="button" class="card-artifact-bar__more" data-side="end" tabindex="-1" :aria-label="t('card.bar.after')" :title="t('card.bar.after')" data-test="card-bar-after" @click="slide(1)"><UIcon name="i-lucide-chevron-right" /></button>
      </div>
      <div class="card-artifact-bar__pos num" role="group" :aria-label="t('card.bar.position')">
        <button type="button" :disabled="!bar.prev" :aria-label="t('card.bar.prev')" :title="`${t('card.bar.prev')} [`" data-test="card-bar-prev" @click="bar.prev && emit('tab', bar.prev)"><UIcon name="i-lucide-chevron-left" /></button>
        <span data-test="card-bar-pos">{{ bar.at ? t("card.bar.at", { at: bar.at, n: bar.count }) : t("card.bar.count", { n: bar.count }, bar.count) }}</span>
        <button type="button" :disabled="!bar.next" :aria-label="t('card.bar.next')" :title="`${t('card.bar.next')} ]`" data-test="card-bar-next" @click="bar.next && emit('tab', bar.next)"><UIcon name="i-lucide-chevron-right" /></button>
      </div>
    </div>
    <div v-if="$slots.end" class="card-artifact-bar__end"><slot name="end" /></div>
  </nav>
</template>
