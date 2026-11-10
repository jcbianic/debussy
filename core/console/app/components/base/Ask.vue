<script setup lang="ts">
// What the Director asks for a step of a card (ADR 0044): each type of artifact its card type declares, none, optional or required,
// and, where `steps` are given, the step it aims at (the next one by default). Presenter: the page holds the form (v-model:form) and
// sends it (`askBody`); the board judges it. Drawn when a card is created, in a decision's form and as a demand of its own.
import type { AskForm, AskHow } from "../../utils/ask";

defineProps<{ types: readonly { id: string; label: string }[]; steps?: readonly { state: string; label: string }[]; title?: string }>();
const form = defineModel<AskForm>("form", { required: true });
const HOWS: readonly { id: AskHow; label: string }[] = [{ id: "", label: "Non" }, { id: "optional", label: "Facultatif" }, { id: "required", label: "Obligatoire" }];
function pick(type: string, how: AskHow) { form.value = { ...form.value, picks: { ...form.value.picks, [type]: how } }; }
function aim(e: Event) { form.value = { ...form.value, to: (e.target as HTMLSelectElement).value }; }
</script>

<template>
  <fieldset v-if="types.length" class="ask" data-test="ask">
    <legend>{{ title ?? "Pour l'étape suivante" }}</legend>
    <label v-if="steps?.length" class="ask__step">Étape visée
      <select :value="form.to" class="select" data-test="ask-step" @change="aim">
        <option value="">l'étape suivante</option>
        <option v-for="s in steps" :key="s.state" :value="s.state">{{ s.label }}</option>
      </select>
    </label>
    <div v-for="t in types" :key="t.id" class="ask__type">
      <span class="ask__label">{{ t.label }}</span>
      <div class="segmented" role="group" :aria-label="t.label" :data-test="`ask-${t.id}`">
        <button v-for="h in HOWS" :key="h.id" type="button" :aria-pressed="(form.picks[t.id] ?? '') === h.id" @click="pick(t.id, h.id)">{{ h.label }}</button>
      </div>
    </div>
  </fieldset>
</template>
