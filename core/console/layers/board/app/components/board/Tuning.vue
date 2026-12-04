<script setup lang="ts">
// The tuning of a card in its form (ADR 0115, card 353): a fold, closed, last, whose head says what the card would run with (« Claude Code · Opus ·
// Haut — défauts de l'agent »); open, the harness, the model and the effort, each with the line that says where its value comes from, and the way
// back to the default. A harness that holds no model (Vibe) locks the other two and warns of what it does not hold; one that cannot launch is
// greyed, with its reason and the link to the account. Presenter: `pick` says what was chosen (a field and a value, "" for the default); the region holds the draft.
import { harnessShown } from "../../../../../app/utils/provider.ts";
import { EFFORTS, MODELS, effortSegments, modelName } from "../../../../../app/utils/models.ts";
import { tk, type MessageKey } from "../../../../../app/utils/i18n.ts";
import type { Tuned, tuningShown } from "../../utils/cardTuning.ts";

const props = defineProps<{ shown: ReturnType<typeof tuningShown>; harnesses: Tuned["harnesses"]; unheld: Tuned["unheld"] }>();
const emit = defineEmits<{ pick: [field: "harness" | "model" | "effort", value: string] }>();
const open = ref(false);
const { t } = useI18n();
const label = useLabel();
const FROM: Record<string, MessageKey> = { agent: tk("board.tuning.fromAgent"), instance: tk("board.tuning.fromInstance"), harness: tk("board.tuning.fromHarness") };
const UNHELD: Record<string, MessageKey> = { pattern: tk("board.tuning.unheld.pattern"), connector: tk("board.tuning.unheld.connector"), relief: tk("board.tuning.unheld.relief") };
const harnessName = (id: string) => props.harnesses.find((h) => h.harness === id)?.name || label(harnessShown(id).label);
const chosen = (field: "harness" | "model" | "effort") => props.shown.origin[field] === "chosen";
const harnessOptions = computed(() => props.harnesses.map((h) => ({ id: h.harness, label: harnessName(h.harness), image: harnessShown(h.harness).logo, ...(h.why ? { disabled: true, hint: h.why } : {}) })));
const reason = computed(() => props.harnesses.find((h) => h.why)?.why ?? "");
const models = computed(() => MODELS.map((m) => ({ id: m.id, label: label(m.label), ...(m.hint ? { hint: label(m.hint) } : {}) })));
const efforts = computed(() => effortSegments(label));
const modelText = computed(() => { const m = MODELS.find((c) => c.id === props.shown.model); return m ? label(m.label) : modelName(props.shown.model); });
const effortText = computed(() => { const e = EFFORTS.find((c) => c.id === props.shown.effort && c.id); return e ? label(e.label) : t("board.tuning.effortNone"); });
const summary = computed(() => {
  const s = props.shown;
  const parts = [harnessName(s.harness), ...(s.locked ? [t("board.tuning.harnessDefaults", { harness: harnessName(s.harness) })] : [modelText.value, effortText.value])];
  const tail = s.count ? t("board.tuning.nChosen", { n: s.count }, s.count) : t(s.from === "agent" ? "board.tuning.defaultsAgent" : "board.tuning.defaultsInstance");
  return `${parts.join(" · ")} — ${tail}`;
});
const source = (field: "harness" | "model" | "effort") => {
  const kind = props.shown.origin[field];
  const value = field === "harness" ? props.shown.harness : props.shown[field];
  return { from: label(FROM[kind] ?? FROM.instance!), value, auto: field === "effort" && !value };
};
</script>

<template>
  <BaseDisclosure v-model:open="open" class="board-tuning" data-test="board-new-card-tuning">
    <template #label>
      <span class="board-tuning__head">
        <span class="board-tuning__title">{{ t("board.tuning.title") }}</span>
        <span class="board-tuning__summary" aria-live="polite" data-test="board-tuning-summary">{{ summary }}</span>
      </span>
      <b v-if="shown.count" class="board-tuning__badge" :data-tone="shown.locked ? 'warn' : undefined">{{ shown.locked ? `⚠ ${unheld.length}` : shown.count }}</b>
    </template>
    <div class="board-tuning__body">
      <div class="board-tuning__set">
        <p class="board-tuning__label">{{ t("board.tuning.harness") }}</p>
        <BaseSegmented :model-value="shown.harness" :options="harnessOptions" :label="t('board.tuning.harness')" class="segmented--harness" data-test="board-tuning-harness" @update:model-value="(v) => emit('pick', 'harness', v)" />
        <p v-if="chosen('harness')" class="board-tuning__source" data-chosen>● {{ t("board.tuning.chosen") }} · <button type="button" class="board-tuning__reset" data-test="board-tuning-harness-reset" @click="emit('pick', 'harness', '')">{{ t("board.tuning.reset") }}</button></p>
        <p v-else class="board-tuning__source">{{ source("harness").from }} · <code>{{ source("harness").value }}</code></p>
        <p v-if="reason" class="board-tuning__source" data-test="board-tuning-why"><UIcon name="i-lucide-plug-zap" class="icon-s" /> {{ reason }} <NuxtLink to="/account">{{ t("board.tuning.account") }}</NuxtLink></p>
      </div>
      <div v-if="shown.locked" class="board-tuning__set">
        <p class="board-tuning__lock" data-test="board-tuning-lock"><UIcon name="i-lucide-lock" class="icon-s" /> {{ t("board.tuning.locked", { harness: harnessName(shown.harness) }) }}</p>
        <BaseNotice tone="warn" icon="i-lucide-triangle-alert" data-test="board-tuning-unheld">
          <span>{{ t("board.tuning.unheldTitle", { harness: harnessName(shown.harness) }) }}
            <ul v-if="unheld.length"><li v-for="u in unheld" :key="u.kind + u.name">{{ label(UNHELD[u.kind] ?? UNHELD.pattern!) }} <code v-if="u.name">{{ u.name }}</code></li></ul>
            {{ t("board.tuning.unheldAfter") }}</span>
        </BaseNotice>
      </div>
      <template v-else>
        <div class="board-tuning__set">
          <p class="board-tuning__label">{{ t("board.tuning.model") }}</p>
          <BaseSegmented :model-value="chosen('model') ? shown.model : ''" :options="models" :label="t('board.tuning.model')" data-test="board-tuning-model" @update:model-value="(v) => emit('pick', 'model', v)" />
          <p v-if="chosen('model')" class="board-tuning__source" data-chosen data-test="board-tuning-model-source">● {{ t("board.tuning.chosen") }} · <button type="button" class="board-tuning__reset" data-test="board-tuning-model-reset" @click="emit('pick', 'model', '')">{{ t("board.tuning.reset") }}</button></p>
          <p v-else class="board-tuning__source" data-test="board-tuning-model-source">{{ source("model").from }} · <code>{{ source("model").value }}</code></p>
        </div>
        <div class="board-tuning__set">
          <p class="board-tuning__label">{{ t("board.tuning.effort") }}</p>
          <BaseSegmented :model-value="chosen('effort') ? shown.effort : ''" :options="efforts" :label="t('board.tuning.effort')" data-test="board-tuning-effort" @update:model-value="(v) => emit('pick', 'effort', v)" />
          <p v-if="chosen('effort')" class="board-tuning__source" data-chosen data-test="board-tuning-effort-source">● {{ t("board.tuning.chosen") }} · <button type="button" class="board-tuning__reset" data-test="board-tuning-effort-reset" @click="emit('pick', 'effort', '')">{{ t("board.tuning.reset") }}</button></p>
          <p v-else class="board-tuning__source" data-test="board-tuning-effort-source">{{ source("effort").from }} · <template v-if="source('effort').auto">{{ t("board.tuning.effortAuto") }}</template><code v-else>{{ source("effort").value }}</code></p>
        </div>
      </template>
      <p class="board-tuning__help" data-test="board-tuning-help"><UIcon name="i-lucide-lock" class="icon-s" /> {{ t("board.tuning.help") }}</p>
    </div>
  </BaseDisclosure>
</template>
