<script setup lang="ts">
// The tuning a card runs with, in its rail, read only (ADR 0115, card 353): the harness, the model and the effort, locked at its creation. Always
// shown on a card of a type that offers it, even when nothing was chosen (« défaut de l'agent · opus »: what its handler's newest session
// runs with, `detail.agents`, already read); a card on a harness that holds no model has the harness's defaults. Presenter: it reads the detail.
import type { CardDetail } from "../../utils/cards";
import { harnessShown } from "../../../../../app/utils/provider.ts";
import { EFFORTS, MODELS, modelName } from "../../../../../app/utils/models.ts";

const props = defineProps<{ detail: CardDetail }>();
const { t } = useI18n();
const label = useLabel();
const chosen = computed(() => props.detail.card.tuning);
const shown = computed(() => props.detail.tunable || !!chosen.value);
const session = computed(() => props.detail.agents.find((a) => a.id === props.detail.activity.handler_agent)?.sessions[0]);
const own = computed(() => ({ harness: chosen.value?.harness ?? "", model: chosen.value?.model ?? "", effort: chosen.value?.effort ?? "" }));
const harness = computed(() => own.value.harness || session.value?.harness || "");
const locked = computed(() => harness.value === "vibe");   // a harness that holds no model: its own
const word = (field: "harness" | "model" | "effort") => ({ harness: t("card.tuning.harness"), model: t("card.tuning.model"), effort: t("card.tuning.effort") })[field];
const value = (field: "harness" | "model" | "effort") => {
  const id = own.value[field] || (field === "harness" ? harness.value : (session.value?.[field] ?? ""));
  if (!id) return field === "effort" && session.value ? t("card.tuning.effortAuto") : "—";
  if (field === "harness") return label(harnessShown(id).label);
  if (field === "model") { const m = MODELS.find((c) => c.id === id); return m ? label(m.label) : modelName(id); }
  const e = EFFORTS.find((c) => c.id === id); return e ? label(e.label) : id;
};
const rows = computed(() => (["harness", "model", "effort"] as const).map((field) => {
  const set = own.value[field];
  const lock = locked.value && field !== "harness";
  return { field, word: word(field), value: lock ? t("card.tuning.harnessDefaults", { harness: label(harnessShown(harness.value).label) }) : value(field), chosen: !!set && !lock, code: lock || set ? "" : (field === "harness" ? harness.value : (session.value?.[field] ?? "")) };
}));
</script>

<template>
  <BaseFold v-if="shown" name="card-rail-tuning" :title="t('card.tuning.title')" icon="i-lucide-sliders-horizontal">
    <template #meta><UIcon name="i-lucide-lock" class="icon-s" /> {{ t("card.tuning.locked") }}</template>
    <dl class="card-tuning">
      <div v-for="r in rows" :key="r.field" class="card-tuning__row" data-test="card-tuning-row">
        <dt>{{ r.word }}</dt>
        <dd><b>{{ r.value }}</b> <small v-if="r.chosen" data-chosen>{{ t("card.tuning.chosen") }}</small><small v-else-if="!locked || r.field === 'harness'">{{ t("card.tuning.fromAgent") }}<template v-if="r.code"> · <code>{{ r.code }}</code></template></small></dd>
      </div>
    </dl>
  </BaseFold>
</template>
