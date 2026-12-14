<script setup lang="ts">
// The bar of the artifacts, at the head of the content in focus and out of it (523): a tab per artifact, under the stage it belongs to, a dot (and its words) on what waits for the Director's answer, `n / N` with ‹ and ›, and the tab
// open kept in view when the tabs overflow. What the page alone knows arrives by slots: `tools` (the card's own views, in the same tablist, after the pieces; `tools` names them, for the tab order), `diff-tally` (in the Diff's tab),
// `end` (« Revue N », « Déplier », in focus only). ← and → move the focus along the tabs, a button's own Enter or click opens.
import type { CardDetail } from "../../utils/cards";

const props = withDefaults(defineProps<{ detail: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract" | "demands">>; tab: string; tools?: readonly string[] }>(), { tools: () => [] });
const emit = defineEmits<{ tab: [tab: string] }>();
const { t } = useI18n();
const bar = computed(() => cardArtifactBar(props.detail, props.tab));
const tongue = useTongue();
const tabs = useTemplateRef<HTMLElement>("tabs");
/** The tab in the tab order is the open one; when none of the bar's is open (the Échange, nothing), the first piece, unless a tool holds it. */
const stop = (x: string) => props.tab === x || (bar.value.at === null && !props.tools.includes(props.tab) && x === bar.value.groups[0]?.tabs[0]?.tab);
/** ← and → move the focus along the tabs of the list, pieces then tools, the focus alone: the list's own keys, not the page's. */
function onKey(e: KeyboardEvent) {
  if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
  const all = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>("[role=tab]")];
  const at = all.indexOf(document.activeElement as HTMLElement);
  e.preventDefault();
  e.stopPropagation();
  all[Math.min(all.length - 1, Math.max(0, at < 0 ? 0 : at + (e.key === "ArrowRight" ? 1 : -1)))]?.focus();
}
/** The open tab, brought into view in the strip: at the mount and when the tab changes. */
const show = () => tabs.value?.querySelector<HTMLElement>("[aria-selected=true]")?.scrollIntoView?.({ inline: "nearest", block: "nearest" });
onMounted(show);
watch(() => props.tab, show, { flush: "post" });
</script>

<template>
  <nav class="card-artifact-bar" :aria-label="t('card.bar.label')" data-test="card-artifact-bar">
    <div ref="tabs" class="card-artifact-bar__tabs" role="tablist" data-test="card-bar-tabs" @keydown="onKey">
      <template v-for="g in bar.groups" :key="g.stage">
        <span v-if="g.stage" class="card-artifact-bar__stage" role="presentation" data-test="card-bar-stage">{{ g.stage }}</span>
        <button
          v-for="x in g.tabs" :id="`card-tab-${x.tab}`" :key="x.tab" type="button" role="tab" class="card-artifact-bar__tab" :aria-selected="tab === x.tab" :tabindex="stop(x.tab) ? 0 : -1"
          :data-test="`card-tab-${x.tab}`" @click="emit('tab', x.tab)"
        >{{ x.label || t("card.tabs.diff") }}<slot v-if="x.tab === CARD_DIFF_TAB" name="diff-tally" /><span v-if="cardDemandMark(detail.demands ?? [], x.tab, tongue)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :title="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :data-missing="detail.demands?.some((d) => d.type === x.tab && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span><i v-if="x.awaits" class="card-artifact-bar__dot" aria-hidden="true" /><span v-if="x.awaits" class="sr-only" data-test="card-bar-awaits">{{ t("card.bar.awaits") }}</span></button>
      </template>
      <slot name="tools" />
    </div>
    <div class="card-artifact-bar__pos num" role="group" :aria-label="t('card.bar.position')">
      <button type="button" :disabled="!bar.prev" :aria-label="t('card.bar.prev')" :title="`${t('card.bar.prev')} [`" data-test="card-bar-prev" @click="bar.prev && emit('tab', bar.prev)"><UIcon name="i-lucide-chevron-left" /></button>
      <span data-test="card-bar-pos">{{ bar.at ?? "–" }} / {{ bar.count }}</span>
      <button type="button" :disabled="!bar.next" :aria-label="t('card.bar.next')" :title="`${t('card.bar.next')} ]`" data-test="card-bar-next" @click="bar.next && emit('tab', bar.next)"><UIcon name="i-lucide-chevron-right" /></button>
    </div>
    <div v-if="$slots.end" class="card-artifact-bar__end"><slot name="end" /></div>
  </nav>
</template>
