<script setup lang="ts">
// The decisions a card awaits, as its board names them, held at the foot of its page as a thin band: a line that stays the same folded or unfolded (a chevron, the decision's
// name, « sur <piece vN> », and its options at the right: an option without a note goes up at once). A click on the title or on the ground of the line unfolds
// the band upwards, Échap or a second click folds it, and `d` (a command of the page) does either. Unfolded, it says the piece the decision is taken on (its version,
// when and by whom it was deposited, since when it waits, « Ouvrir » when the reading shows another one) and, at its right, « Conséquences », a button that says for each option what its data
// says (a green option names the stage it opens, `opens`, read in the course), folded unless the viewer opened it (the page holds it, in a session cookie). An option that asks for a note opens its field, with Annuler and Envoyer, only then.
// What the Director asks for a coming step (BaseAsk) stays offered on its folded line. The card computes what it awaits; this draws it and says what was chosen.
import type { CardAwaited, CardChoice, CardGroup } from "../../utils/cards";

const props = withDefaults(
  defineProps<{ decisions: readonly CardAwaited[]; busy: boolean; failure: string; groups?: readonly CardGroup[]; viewing?: string; types?: readonly { id: string; label: string }[]; steps?: readonly { state: string; label: string; demandable: readonly string[] }[]; opens?: Readonly<Record<string, string>>; lands?: Readonly<Record<string, string>> }>(),
  { groups: () => [], viewing: undefined, types: () => [], steps: () => [], opens: () => ({}), lands: () => ({}) },
);
const { t } = useI18n();
const tongue = useTongue();
const { lasting, shortTime } = useFormat();
const emit = defineEmits<{ decide: [choice: CardChoice]; open: [type: string] }>();
const open = defineModel<boolean>("open", { default: true });
const consequences = defineModel<boolean>("consequences", { default: false });
const notes = ref<Record<string, string>>({});
const files = ref<Record<string, File[]>>({});   // what goes with each note
const picked = ref<{ decision: string; option: string } | null>(null);   // the option that asks for a note, chosen: its field is drawn
const ask = ref(emptyAsk());
const titles = ref<HTMLElement[]>([]);
const rows = computed(() => props.decisions.map((x) => ({ x, on: cardDecisionOn(x, props.groups), says: cardConsequences(x.options, tongue.value, props.opens[x.id], props.lands[x.id]) })));
function send(decision: string, option: string) {
  const asked = askBody(ask.value);
  emit("decide", { decision, option, note: (notes.value[decision] ?? "").trim(), ...((files.value[decision] ?? []).length ? { files: files.value[decision] } : {}), ...(asked ? { ask: asked } : {}) });
  forget(decision);
  ask.value = emptyAsk();
}
function forget(decision: string) {
  notes.value = { ...notes.value, [decision]: "" };
  files.value = { ...files.value, [decision]: [] };
  if (picked.value?.decision === decision) picked.value = null;
}
/** An option that asks for a note opens its field (the band unfolds to show it); any other goes up at once. */
function choose(x: CardAwaited, option: string) {
  if (!x.options.find((o) => o.id === option)?.note) return send(x.id, option);
  picked.value = { decision: x.id, option };
  open.value = true;
}
/** Envoyer, or Ctrl/Cmd+Enter in the note: the option chosen goes up once its note is written. */
function submit(x: CardAwaited) {
  const o = x.options.find((o) => o.id === (picked.value?.decision === x.id ? picked.value.option : undefined));
  if (o && !props.busy && cardCanChoose(o, notes.value[x.id] ?? "")) send(x.id, o.id);
}
/** Whether an option is the main button: the one chosen when a note is asked, else the green one. */
const main = (x: CardAwaited, id: string) => (picked.value?.decision === x.id ? picked.value.option === id : !!x.options.find((o) => o.id === id)?.green);
/** A click on the line unfolds or folds the band, but for the options and « Ouvrir », which act. */
function onBar(e: MouseEvent) {
  if (!(e.target as Element).closest(".card-options, .card-decision__open")) open.value = !open.value;
}
/** The band's own margin, around its line (the section, an article), is the line's: a click there acts as one on the ground. */
function onMargin(e: MouseEvent) {
  const el = e.target as Element;
  if (el === e.currentTarget || el.classList.contains("card-decision")) open.value = !open.value;
}
function fold() {
  if (!open.value) return;
  open.value = false;
  void nextTick(() => titles.value[0]?.focus());
}
</script>

<template>
  <section class="card-ask" :aria-label="t('card.decisions.label')" :data-open="open" data-test="card-decisions" @click="onMargin" @keydown.esc="fold">
    <article v-for="({ x, on, says }, i) in rows" :key="x.id" class="card-decision" :data-decision="x.id">
      <div class="card-decision__bar" data-test="card-decision-bar" @click="onBar">
        <button ref="titles" type="button" class="card-decision__title" :aria-expanded="open" :data-decision-label="x.id" data-test="card-decision-toggle">
          <UIcon name="i-lucide-chevron-up" class="card-decision__chevron" />
          <UIcon name="i-lucide-gavel" />
          <b>{{ x.label }}</b>
        </button>
        <small v-if="on" class="card-decision__on" data-test="card-decision-on">{{ t("card.decisions.on") }} {{ t("card.decisions.piece", { label: on.label, n: on.n }) }}</small>
        <small v-else-if="x.on.length" class="card-decision__on" data-test="card-decision-on">{{ t("card.decisions.onThese", { names: x.on.join(", ") }) }}</small>
        <div class="card-options">
          <UButton
            v-for="o in x.options" :key="o.id" size="lg" class="card-options__btn" :color="main(x, o.id) ? 'primary' : 'neutral'" :variant="main(x, o.id) ? 'solid' : 'outline'"
            :label="o.label" :loading="busy" :data-note="o.note || undefined" :data-test="`card-option-${x.id}-${o.id}`"
            @click="choose(x, o.id)"
          />
        </div>
      </div>
      <div class="card-decision__fold" :inert="!open || undefined" data-test="card-decision-body">
        <div class="card-decision__body">
          <div class="card-decision__piece" data-test="card-decision-piece">
            <small v-if="on" data-test="card-decision-deposit">{{ t("card.decisions.deposit", { time: shortTime(on.at), who: on.by }) }}</small>
            <small v-if="x.since" class="num" data-test="card-decision-since">{{ t("card.decisions.since", { time: lasting(x.waiting) }) }}</small>
            <button v-if="on && viewing !== undefined && on.type !== viewing" type="button" class="card-link card-decision__open" data-test="card-decision-open" @click="emit('open', on.type)">{{ t("card.decisions.open") }}</button>
            <button type="button" class="card-decision__more" :aria-expanded="consequences" data-test="card-consequences-toggle" @click="consequences = !consequences">
              {{ t("card.decisions.consequences.toggle") }}<UIcon :name="consequences ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" />
            </button>
          </div>
          <ul v-if="consequences" class="card-decision__says" data-test="card-consequences">
            <li v-for="s in says" :key="s.id"><b>{{ s.label }}</b> {{ s.text }}</li>
          </ul>
          <div v-if="picked?.decision === x.id" class="card-decision__note">
            <BaseComposer surface="decision-note" :about="`card:${x.id}`" :model-value="notes[x.id] ?? ''" mode="form" :placeholder="t('card.decisions.note')" :data-test="`card-note-${x.id}`" :files="files[x.id] ?? []" @update:model-value="(v) => (notes[x.id] = v)" @update:files="(f) => (files[x.id] = f ?? [])" @submit="submit(x)" />
            <div class="card-decision__noteact">
              <UButton size="sm" color="neutral" variant="ghost" :label="t('card.decisions.cancel')" :data-test="`card-note-cancel-${x.id}`" @click="forget(x.id)" />
              <UButton size="sm" color="primary" :label="t('card.decisions.send')" :loading="busy" :disabled="!(notes[x.id] ?? '').trim()" :data-test="`card-note-send-${x.id}`" @click="submit(x)" />
            </div>
          </div>
          <BaseAsk v-if="i === rows.length - 1" v-model:form="ask" :types="types" :steps="steps" />
        </div>
      </div>
    </article>
    <BaseNotice v-if="failure" class="card-ask__failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </section>
</template>
