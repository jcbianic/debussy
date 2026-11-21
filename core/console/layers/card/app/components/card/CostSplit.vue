<script setup lang="ts">
// What the card cost, split three ways that each add up to the total: by who worked (its handler, each agent it delegated to), by
// model (in families; estimated when a run did not say which model served it), and by phase of its timeline. The brick computed it all.
import type { CardCost } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ cost: CardCost }>();
const splits = computed(() => {
  const c = props.cost;
  return [
    { key: "parts", title: t("card.cost.byWho"), rows: c.parts.map((p) => ({ label: cardCostPartLabel(p, tongue.value), cost_usd: p.cost_usd })) },
    { key: "models", title: t("card.cost.byModel"), rows: c.families.map((f) => ({ label: cardCostFamilyLabel(f, tongue.value), cost_usd: f.cost_usd })) },
    { key: "phases", title: t("card.cost.byPhase"), rows: c.phases.map((p) => ({ label: p.label || t("card.cost.beforeFirst"), cost_usd: p.cost_usd })) },
  ];
});
</script>

<template>
  <section class="card-cost" data-test="card-cost">
    <p class="timeline__title">{{ t("card.cost.title") }} · <b class="num" data-test="card-cost-total">{{ usd(cost.total_usd) }}</b></p>
    <BaseEmpty v-if="!cost.total_usd">{{ t("card.cost.none") }}</BaseEmpty>
    <div v-else class="card-cost__splits">
      <div v-for="s in splits" :key="s.key" :data-test="`card-cost-${s.key}`">
        <h3 class="card-cost__head">{{ s.title }}</h3>
        <BaseBars :bars="cardCostBars(s.rows, cost.total_usd)" :from="s.rows[0]?.label ?? ''" :to="s.rows.at(-1)?.label ?? ''" :label="s.title" values />
        <ul class="card-cost__rows">
          <li v-for="(r, i) in s.rows" :key="i" data-test="card-cost-row"><span>{{ r.label }}</span><b class="num">{{ usd(r.cost_usd) }}</b></li>
        </ul>
      </div>
    </div>
  </section>
</template>
