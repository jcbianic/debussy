<script setup lang="ts">
// The tuning a card runs with, in its rail, read only (ADR 0115, card 353): the harness, the model and the effort, locked at its creation. It shows
// what the domain says (`detail.tuned`, worked out by Agent: each value and where it comes from, the harnesses and whether each holds a model),
// always on a card of a type that offers it, even when nothing was chosen and before any session. It computes nothing and names no harness.
import type { CardDetail } from "../../utils/cards";
import { harnessShown } from "../../../../../app/utils/provider.ts";
import { EFFORTS, modelChoiceLabel } from "../../../../../app/utils/models.ts";
import { tk, type MessageKey } from "../../../../../app/utils/i18n.ts";

const props = defineProps<{ detail: CardDetail }>();
const { t } = useI18n();
const label = useLabel();
const FROM: Record<string, MessageKey> = { agent: tk("card.tuning.fromAgent"), instance: tk("card.tuning.fromInstance"), harness: tk("card.tuning.fromHarness") };
const tuned = computed(() => props.detail.tuned);
const harness = computed(() => {
  const h = tuned.value?.harnesses.find((x) => x.harness === tuned.value?.harness);
  return { name: h?.name || label(harnessShown(tuned.value?.harness).label), models: h?.models !== false };
});
const origin = (from: string) => (from === "asked" ? { chosen: true, text: t("card.tuning.chosen") } : { chosen: false, text: label(FROM[from] ?? FROM.instance!) });
const rows = computed(() => {
  const x = tuned.value;
  if (!x) return [];
  const lock = t("card.tuning.harnessDefaults", { harness: harness.value.name });
  const effort = EFFORTS.find((e) => e.id && e.id === x.effort);
  return [
    { field: "harness", word: t("card.tuning.harness"), value: harness.value.name, code: x.harness, ...origin(x.harness_from) },
    harness.value.models
      ? { field: "model", word: t("card.tuning.model"), value: modelChoiceLabel(x.model, label), code: x.model, ...origin(x.model_from) }
      : { field: "model", word: t("card.tuning.model"), value: lock, code: "", chosen: false, text: "" },
    harness.value.models
      ? { field: "effort", word: t("card.tuning.effort"), value: effort ? label(effort.label) : t("card.tuning.effortAuto"), code: x.effort, ...origin(x.effort_from) }
      : { field: "effort", word: t("card.tuning.effort"), value: lock, code: "", chosen: false, text: "" },
  ];
});
</script>

<template>
  <BaseFold v-if="tuned" name="card-rail-tuning" :title="t('card.tuning.title')" icon="i-lucide-sliders-horizontal">
    <template #meta><UIcon name="i-lucide-lock" class="icon-s" /> {{ t("card.tuning.locked") }}</template>
    <dl class="card-tuning">
      <div v-for="r in rows" :key="r.field" class="card-tuning__row" data-test="card-tuning-row">
        <dt>{{ r.word }}</dt>
        <dd><b>{{ r.value }}</b> <small v-if="r.chosen" data-chosen>{{ r.text }}</small><small v-else-if="r.text">{{ r.text }}<template v-if="r.code"> · <code>{{ r.code }}</code></template></small></dd>
      </div>
    </dl>
  </BaseFold>
</template>
