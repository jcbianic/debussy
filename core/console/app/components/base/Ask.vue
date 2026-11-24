<script setup lang="ts">
// What the Director asks for a step of a card (ADR 0044): the step it aims at (`steps`, the states ahead that declare what may be
// demanded for them) and, for that step, each type of artifact it makes demandable, none, optional or required. Presenter: the page
// holds the form (v-model:form) and sends it (`askBody`); the board judges it. The form follows the step: `to` is always one of
// `steps` (the first by default) and a pick no longer demandable for it is dropped. Drawn when a card is created, in a decision's
// form and as a demand of its own. Folded by default to a line that says what is asked; unfolded, a chip per type (a click toggles
// none / optional) and a padlock (required). `flat` (the creation of a card, whose one step is implicit, ADR 0044) shows no fold, no
// summary and no step choice: a field label, the chips, and a help that says the padlock's step.
import type { AskForm, AskHow } from "../../utils/ask";

type Step = { state: string; label: string; demandable: readonly string[] };
const props = defineProps<{ types: readonly { id: string; label: string }[]; steps: readonly Step[]; title?: string; flat?: boolean }>();
const form = defineModel<AskForm>("form", { required: true });
const { t } = useI18n();
const open = ref(false);
const id = useId();
const step = computed(() => props.steps.find((s) => s.state === form.value.to) ?? props.steps[0]);
const offered = computed(() => props.types.filter((t) => step.value?.demandable.includes(t.id)));
watch([step, form], () => {   // the form follows its step: aimed at one of them, holding only what it makes demandable
  const s = step.value;
  if (!s) return;
  const kept = Object.fromEntries(Object.entries(form.value.picks).filter(([type]) => s.demandable.includes(type)));
  if (form.value.to !== s.state || Object.keys(kept).length !== Object.keys(form.value.picks).length) form.value = { to: s.state, picks: kept };
}, { immediate: true });
const how = (type: string): AskHow => form.value.picks[type] ?? "";
const summary = computed(() => {
  const n = (h: AskHow) => Object.values(form.value.picks).filter((x) => x === h).length;
  const parts = [n("optional") ? t("shell.ask.optional", { n: n("optional") }, n("optional")) : "", n("required") ? t("shell.ask.required", { n: n("required") }, n("required")) : ""];
  return parts.filter(Boolean).join(", ") || t("shell.ask.nothing");
});
function pick(type: string, to: AskHow) { form.value = { ...form.value, picks: { ...form.value.picks, [type]: to } }; }
function aim(e: Event) { form.value = { ...form.value, to: (e.target as HTMLSelectElement).value }; }
</script>

<template>
  <section v-if="offered.length" class="ask" :class="{ 'ask--flat': flat }" data-test="ask">
    <span v-if="flat" :id="`${id}-label`" class="ask__label" data-test="ask-label">{{ title ?? t('shell.ask.title') }}</span>
    <button v-else type="button" class="ask__head" :aria-expanded="open" data-test="ask-toggle" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" />
      <span class="ask__title">{{ title ?? t('shell.ask.title') }}</span>
      <small class="ask__summary" data-test="ask-summary">{{ summary }}</small>
    </button>
    <div v-if="flat || open" class="ask__body">
      <label v-if="!flat" class="ask__step">{{ t('shell.ask.step') }}
        <select :value="step?.state" class="select" data-test="ask-step" @change="aim">
          <option v-for="s in steps" :key="s.state" :value="s.state">{{ s.label }}</option>
        </select>
      </label>
      <div class="ask__chips" :role="flat ? 'group' : undefined" :aria-labelledby="flat ? `${id}-label` : undefined" :aria-describedby="flat ? `${id}-help` : undefined">
        <div v-for="kind in offered" :key="kind.id" class="ask__chip" :data-how="how(kind.id)" role="group" :aria-label="kind.label" :data-test="`ask-${kind.id}`">
          <button type="button" class="ask__pick" :aria-pressed="how(kind.id) !== ''" :title="how(kind.id) ? t('shell.ask.remove') : t('shell.ask.askOptional')" @click="pick(kind.id, how(kind.id) ? '' : 'optional')">{{ kind.label }}</button>
          <button type="button" class="ask__lock" :aria-pressed="how(kind.id) === 'required'" :aria-label="t('shell.ask.requiredFor', { kind: kind.label })" :title="how(kind.id) === 'required' ? t('shell.ask.requiredTitle') : t('shell.ask.makeRequired')" @click="pick(kind.id, how(kind.id) === 'required' ? 'optional' : 'required')">
            <UIcon :name="how(kind.id) === 'required' ? 'i-lucide-lock' : 'i-lucide-lock-open'" />
          </button>
        </div>
      </div>
      <p v-if="flat" :id="`${id}-help`" class="ask__help" data-test="ask-help">{{ t('shell.ask.lockBefore', { step: step?.label }) }}</p>
    </div>
  </section>
</template>
