<script setup lang="ts">
// What the Director asks for a step of a card (ADR 0044): the step it aims at (`steps`, the states ahead that declare what may be
// demanded for them) and, for that step, each type of artifact it makes demandable, none, optional or required. Presenter: the page
// holds the form (v-model:form) and sends it (`askBody`); the board judges it. The form follows the step: `to` is always one of
// `steps` (the first by default) and a pick no longer demandable for it is dropped. Drawn when a card is created, in a decision's
// form and as a demand of its own.
import type { AskForm, AskHow } from "../../utils/ask";

type Step = { state: string; label: string; demandable: readonly string[] };
const props = defineProps<{ types: readonly { id: string; label: string }[]; steps: readonly Step[]; title?: string }>();
const form = defineModel<AskForm>("form", { required: true });
const HOWS: readonly { id: AskHow; label: string }[] = [{ id: "", label: "Non" }, { id: "optional", label: "Facultatif" }, { id: "required", label: "Obligatoire" }];
const step = computed(() => props.steps.find((s) => s.state === form.value.to) ?? props.steps[0]);
const offered = computed(() => props.types.filter((t) => step.value?.demandable.includes(t.id)));
watch([step, form], () => {   // the form follows its step: aimed at one of them, holding only what it makes demandable
  const s = step.value;
  if (!s) return;
  const kept = Object.fromEntries(Object.entries(form.value.picks).filter(([type]) => s.demandable.includes(type)));
  if (form.value.to !== s.state || Object.keys(kept).length !== Object.keys(form.value.picks).length) form.value = { to: s.state, picks: kept };
}, { immediate: true });
function pick(type: string, how: AskHow) { form.value = { ...form.value, picks: { ...form.value.picks, [type]: how } }; }
function aim(e: Event) { form.value = { ...form.value, to: (e.target as HTMLSelectElement).value }; }
</script>

<template>
  <fieldset v-if="offered.length" class="ask" data-test="ask">
    <legend>{{ title ?? "Pour une étape à venir" }}</legend>
    <label class="ask__step">Étape visée
      <select :value="step?.state" class="select" data-test="ask-step" @change="aim">
        <option v-for="s in steps" :key="s.state" :value="s.state">{{ s.label }}</option>
      </select>
    </label>
    <div v-for="t in offered" :key="t.id" class="ask__type">
      <span class="ask__label">{{ t.label }}</span>
      <div class="segmented" role="group" :aria-label="t.label" :data-test="`ask-${t.id}`">
        <button v-for="h in HOWS" :key="h.id" type="button" :aria-pressed="(form.picks[t.id] ?? '') === h.id" @click="pick(t.id, h.id)">{{ h.label }}</button>
      </div>
    </div>
  </fieldset>
</template>
