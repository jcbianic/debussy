<script setup lang="ts">
// What the Director asks for a step of a card (ADR 0044): each type of artifact its card type declares, none, optional or required,
// and, where `steps` are given, the step it aims at (the next one by default). Presenter: the page holds the form (v-model:form) and
// sends it (`askBody`); the board judges it. Drawn when a card is created, in a decision's form and as a demand of its own.
// Folded by default to a line that says what is asked; unfolded, a chip per type (a click toggles none / optional) and a padlock
// (required).
import type { AskForm, AskHow } from "../../utils/ask";

defineProps<{ types: readonly { id: string; label: string }[]; steps?: readonly { state: string; label: string }[]; title?: string }>();
const form = defineModel<AskForm>("form", { required: true });
const open = ref(false);
const how = (type: string): AskHow => form.value.picks[type] ?? "";
const summary = computed(() => {
  const n = (h: AskHow) => Object.values(form.value.picks).filter((x) => x === h).length;
  const parts = [n("optional") ? `${n("optional")} facultatif${n("optional") > 1 ? "s" : ""}` : "", n("required") ? `${n("required")} obligatoire${n("required") > 1 ? "s" : ""}` : ""];
  return parts.filter(Boolean).join(", ") || "rien";
});
function pick(type: string, to: AskHow) { form.value = { ...form.value, picks: { ...form.value.picks, [type]: to } }; }
function aim(e: Event) { form.value = { ...form.value, to: (e.target as HTMLSelectElement).value }; }
</script>

<template>
  <section v-if="types.length" class="ask" data-test="ask">
    <button type="button" class="ask__head" :aria-expanded="open" data-test="ask-toggle" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" />
      <span class="ask__title">{{ title ?? "Pour l'étape suivante" }}</span>
      <small class="ask__summary" data-test="ask-summary">{{ summary }}</small>
    </button>
    <div v-if="open" class="ask__body">
      <label v-if="steps?.length" class="ask__step">Étape visée
        <select :value="form.to" class="select" data-test="ask-step" @change="aim">
          <option value="">l'étape suivante</option>
          <option v-for="s in steps" :key="s.state" :value="s.state">{{ s.label }}</option>
        </select>
      </label>
      <div class="ask__chips">
        <div v-for="t in types" :key="t.id" class="ask__chip" :data-how="how(t.id)" role="group" :aria-label="t.label" :data-test="`ask-${t.id}`">
          <button type="button" class="ask__pick" :aria-pressed="how(t.id) !== ''" :title="how(t.id) ? 'Retirer' : 'Demander, facultatif'" @click="pick(t.id, how(t.id) ? '' : 'optional')">{{ t.label }}</button>
          <button type="button" class="ask__lock" :aria-pressed="how(t.id) === 'required'" :aria-label="`${t.label} : obligatoire`" :title="how(t.id) === 'required' ? 'Obligatoire' : 'Rendre obligatoire'" @click="pick(t.id, how(t.id) === 'required' ? 'optional' : 'required')">
            <UIcon :name="how(t.id) === 'required' ? 'i-lucide-lock' : 'i-lucide-lock-open'" />
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
