<script setup lang="ts">
// A steward's rule, folded: the trigger, the threshold and the pool, the holders and their shares, the brief, and « Demander un changement au
// Board Steward » (the file is written by him, ADR 0065). Presenter.
import type { BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ entry: BoardStewardState; stateLabel: string; now: number }>();
defineEmits<{ ask: [] }>();
const facts = computed(() => {
  const e = props.entry;
  return e.kind === "task"
    ? [{ label: "Déclencheur", value: "Une carte arrêtée" }, { label: "Seuil · pool", value: `${boardMinutesText(e.stalled)} · ${e.pool} ${e.pool > 1 ? "cartes" : "carte"}` }, { label: "Prochaine échéance", value: boardStewardNext(e, props.now) }]
    : [{ label: "Déclencheur", value: e.after ? `Après ${boardMinutesText(e.after)} dans l'état` : "Entrée dans l'état" }, { label: "État", value: props.stateLabel }, { label: "Prochaine échéance", value: boardStewardNext(e, props.now) }];
});
</script>

<template>
  <details class="steward-rule" data-test="steward-rule">
    <summary><UIcon name="i-lucide-chevron-right" class="icon-s steward-rule__chev" /><span class="steward-label">Sa règle</span><small data-test="stewards-does">{{ boardStewardDoes(entry, stateLabel) }}</small></summary>
    <div class="steward-rule__in">
      <div class="steward-facts"><div v-for="f in facts" :key="f.label"><span class="steward-label">{{ f.label }}</span><b>{{ f.value }}</b></div></div>
      <ul class="stewards-panel__holders" data-test="stewards-holders">
        <li v-for="h in entry.post.agents" :key="h.agent"><b>{{ h.agent_name }}</b><small class="num">{{ h.share }} %</small></li>
      </ul>
      <pre class="stewards-panel__pre" data-test="stewards-brief">{{ entry.brief }}</pre>
      <p class="steward-rule__ask">Le fichier du board est écrit par son Board Steward. <button type="button" class="board-link" data-test="stewards-ask" @click="$emit('ask')">Lui demander un changement</button></p>
    </div>
  </details>
</template>
