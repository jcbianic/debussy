<script setup lang="ts">
import type { PropType } from "vue";
import type { Recommendation } from "~/utils/recommendations";
// Recommandations : calculées sur la période, chacune avec l'effet chiffré et le bouton qui change le levier correspondant.
const props = defineProps({ recs: { type: Array as PropType<Recommendation[]>, required: true } });
const { gw, applyRecommendation } = useControl();
const KIND = { model: "Modèle", ceiling: "Plafond", "cloud-short": "Placement", turns: "Tours max" } as const;
</script>

<template>
  <ControlCard title="Recommandations" hint="Calculées sur la période. « Appliquer » change le levier, annulable.">
    <p v-if="!props.recs.length" class="empty">Rien à recommander : aucun levier ne paraît mal réglé sur cette période.</p>
    <ul v-else class="recs" role="list">
      <li v-for="r in props.recs" :key="r.id">
        <span class="kind">{{ KIND[r.kind] }}</span>
        <div class="tx"><b>{{ r.title }}</b><p>{{ r.detail }}</p><p class="fx num">{{ r.effect }}</p></div>
        <UButton v-if="!gw.live.value" label="Appliquer" icon="i-lucide-check" size="sm" @click="applyRecommendation(r)" />
      </li>
    </ul>
  </ControlCard>
</template>

<style scoped>
.empty { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.recs { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.recs li { display: grid; grid-template-columns: 84px minmax(0, 1fr) auto; align-items: start; gap: 14px; padding: 12px 4px; border-bottom: 1px solid var(--sk-line); }
.kind { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-accent); padding-top: 3px; }
.tx { display: flex; flex-direction: column; gap: 3px; min-width: 0; font-size: 13.5px; } .tx p { margin: 0; font-size: 12.5px; color: var(--sk-ink2); flex: none; } .tx .fx { color: var(--sk-ink); font-weight: 500; }
@media (max-width: 600px) { .recs li { grid-template-columns: minmax(0, 1fr) auto; } .kind { grid-column: 1 / -1; padding: 0; } }
</style>
