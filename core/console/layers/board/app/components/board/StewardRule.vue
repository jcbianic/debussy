<script setup lang="ts">
// A steward's rule, folded: the trigger, the threshold and the pool, the holders and their shares, the brief, and « Demander un changement au
// Board Steward » (the file is written by him, ADR 0065). Presenter.
import type { BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ entry: BoardStewardState; stateLabel: string; now: number }>();
defineEmits<{ ask: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => {
  const e = props.entry;
  return e.kind === "task"
    ? [{ label: t("board.panel.trigger"), value: t("board.panel.triggerTask") }, { label: t("board.panel.threshold"), value: t("board.panel.thresholdValue", { stalled: boardMinutesText(e.stalled, tongue.value), n: e.pool }, e.pool) }, { label: t("board.panel.next"), value: boardStewardNext(e, props.now, tongue.value) }]
    : [{ label: t("board.panel.trigger"), value: e.after ? t("board.panel.triggerAfter", { after: boardMinutesText(e.after, tongue.value) }) : t("board.panel.triggerEntry") }, { label: t("board.panel.state"), value: props.stateLabel }, { label: t("board.panel.next"), value: boardStewardNext(e, props.now, tongue.value) }];
});
</script>

<template>
  <details class="steward-rule" data-test="steward-rule">
    <summary><UIcon name="i-lucide-chevron-right" class="icon-s steward-rule__chev" /><span class="steward-label">{{ t('board.rule.title') }}</span><small data-test="stewards-does">{{ boardStewardDoes(entry, stateLabel, tongue) }}</small></summary>
    <div class="steward-rule__in">
      <div class="steward-facts"><div v-for="f in facts" :key="f.label"><span class="steward-label">{{ f.label }}</span><b>{{ f.value }}</b></div></div>
      <ul class="stewards-panel__holders" data-test="stewards-holders">
        <li v-for="h in entry.post.agents" :key="h.agent"><b>{{ h.agent_name }}</b><small class="num">{{ h.share }} %</small></li>
      </ul>
      <pre class="stewards-panel__pre" data-test="stewards-brief">{{ entry.brief }}</pre>
      <i18n-t keypath="board.rule.askNote" tag="p" class="steward-rule__ask"><template #ask><button type="button" class="board-link" data-test="stewards-ask" @click="$emit('ask')">{{ t('board.rule.ask') }}</button></template></i18n-t>
    </div>
  </details>
</template>
