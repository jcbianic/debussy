<script setup lang="ts">
// The decisions a card awaits, as a thin band at the foot of its page. The field is always there: a note goes up with the option clicked, and an option that asks for a note, clicked on an empty field, goes nowhere (« Note requise »).
// A press on an option does not take the focus from the field: the line would move under the pointer as the field's foot goes. Comments waiting in the review's buffer go with the verdict (`carried`). The card computes what it awaits; this draws it. `other`: it awaits a Director who is not its reader, so no option calls: each is a secondary button.
import type { CardAwaited, CardChoice, CardGroup, CardRefusal } from "../../utils/cards";

const uid = useId();

const props = withDefaults(
  defineProps<{ decisions: readonly CardAwaited[]; other?: boolean; unread?: boolean; busy: boolean; failure: string; stale?: CardRefusal | null; groups?: readonly CardGroup[]; viewing?: string; types?: readonly { id: string; label: string }[]; steps?: readonly { state: string; label: string; demandable: readonly string[] }[]; opens?: Readonly<Record<string, string>>; lands?: Readonly<Record<string, string>>; armed?: boolean; carried?: { pieces: number; diff: number; going: number } }>(),
  { stale: null, other: false, unread: false, armed: false, carried: () => ({ pieces: 0, diff: 0, going: 0 }), groups: () => [], viewing: undefined, types: () => [], steps: () => [], opens: () => ({}), lands: () => ({}) },
);
const { t } = useI18n();
const tongue = useTongue();
const { lasting, shortTime } = useFormat();
const emit = defineEmits<{ decide: [choice: CardChoice]; open: [type: string]; carried: [which: "pieces" | "diff"] }>();
const going = computed(() => props.carried.going);
const open = defineModel<boolean>("open", { default: true });
const consequences = defineModel<boolean>("consequences", { default: false });
const notes = ref<Record<string, string>>({});
const files = ref<Record<string, File[]>>({});
const required = ref<Record<string, boolean>>({});
const composers: Record<string, { focus: () => void } | null> = {};
const ask = ref(emptyAsk());
const titles = ref<HTMLElement[]>([]);
const rows = computed(() => props.decisions.map((x) => ({ x, quiet: x.options.filter((o) => cardOptionQuiet(x.options, o.id)).map((o) => o.id), on: cardDecisionOn(x, props.groups), main: cardMainOption(x.options, notes.value[x.id] ?? "")?.id, says: cardConsequences(x.options, tongue.value, props.opens[x.id], props.lands[x.id], props.armed) })));
function send(decision: string, option: string) {
  const asked = askBody(ask.value);
  emit("decide", { decision, option, note: (notes.value[decision] ?? "").trim(), ...((files.value[decision] ?? []).length ? { files: files.value[decision] } : {}), ...(asked ? { ask: asked } : {}) });
  forget(decision);
  ask.value = emptyAsk();
}
/** A decision refused STALE comes back to the field as it was written, even when the band was drawn again since (the page says so with `stale`, which keeps what was written). */
watch(() => props.stale, (s) => {
  if (!s) return;
  const { decision, note, files: kept, ask: asked } = s.choice;
  notes.value = { ...notes.value, [decision]: note };
  files.value = { ...files.value, [decision]: kept ?? [] };
  ask.value = asked ? askForm(asked) : emptyAsk();
}, { immediate: true });
function forget(decision: string) {
  notes.value = { ...notes.value, [decision]: "" };
  files.value = { ...files.value, [decision]: [] };
  required.value = { ...required.value, [decision]: false };
}
function choose(x: CardAwaited, option: string) {
  if (props.busy) return;
  const o = x.options.find((o) => o.id === option);
  if (!o) return;
  if (cardCanChoose(o, notes.value[x.id] ?? "", going.value)) return send(x.id, option);
  required.value = { ...required.value, [x.id]: true };
  composers[x.id]?.focus();
}
function submit(x: CardAwaited, main: string | undefined) {
  if (main) choose(x, main);
}
function onBar(e: MouseEvent) {
  if (!(e.target as Element).closest(".card-options, .card-decision__open, .card-decision__note")) open.value = !open.value;
}
/** The band's own margin, around its line, is the line's: a click there acts as one on the ground. */
function onMargin(e: MouseEvent) {
  const el = e.target as Element;
  if (el === e.currentTarget || el.classList.contains("card-decision")) open.value = !open.value;
}
/** Échap folds the band, but not when the composer just used it to close its mentions; from the field the focus stays there, elsewhere it goes to the title. */
function fold(e: KeyboardEvent) {
  if (e.defaultPrevented || !open.value) return;
  open.value = false;
  if (!(e.target as Element).closest(".card-decision__note")) void nextTick(() => titles.value[0]?.focus());
}
</script>

<template>
  <section class="card-ask" :aria-label="t('card.decisions.label')" :data-open="open" data-test="card-decisions" @click="onMargin" @keydown.esc="fold">
    <article v-for="({ x, quiet, on, main, says }, i) in rows" :key="x.id" class="card-decision" :data-decision="x.id">
      <div class="card-decision__bar" data-test="card-decision-bar" @click="onBar">
        <div class="card-decision__head">
          <button ref="titles" type="button" class="card-decision__title" :aria-expanded="open" :data-decision-label="x.id" data-test="card-decision-toggle">
            <UIcon name="i-lucide-chevron-up" class="card-decision__chevron" />
            <UIcon name="i-lucide-gavel" />
            <b>{{ x.label }}</b>
          </button>
          <small v-if="on" class="card-decision__on" data-test="card-decision-on">{{ t("card.decisions.on") }} {{ t("card.decisions.piece", { label: on.label, n: on.n }) }}</small>
          <small v-else-if="x.on.length" class="card-decision__on" data-test="card-decision-on">{{ t("card.decisions.onThese", { names: x.on.join(", ") }) }}</small>
          <small v-if="unread && i === 0" class="card-decision__unread" data-test="card-decision-unread">{{ t("card.decisions.diffUnread") }}</small>
        </div>
        <div class="card-decision__note">
          <BaseComposer :ref="(c) => (composers[x.id] = c as { focus: () => void } | null)" surface="decision-note" :about="`card:${x.id}`" :model-value="notes[x.id] ?? ''" mode="form" :placeholder="going ? t('card.decisions.noteCarried') : t('card.decisions.note')" :data-test="`card-note-${x.id}`" :files="files[x.id] ?? []"
                        :aria-describedby="`${uid}-${x.id}`" :aria-invalid="required[x.id] || undefined"
                        @update:model-value="(v) => { notes[x.id] = v; required[x.id] = false; }" @update:files="(f) => (files[x.id] = f ?? [])" @submit="submit(x, main)" />
          <div :id="`${uid}-${x.id}`" class="card-decision__live" aria-live="polite">
            <small v-if="required[x.id]" class="card-decision__required" :data-test="`card-note-required-${x.id}`">{{ t("card.decisions.noteRequired") }}</small>
          </div>
        </div>
        <div class="card-options" @mousedown.prevent>
          <template v-for="o in x.options" :key="o.id">
            <UButton
              v-if="!quiet.includes(o.id)" size="lg" class="card-options__btn" :color="main === o.id && !other ? 'primary' : 'neutral'" :variant="main === o.id && !other ? 'solid' : 'outline'"
              :label="o.label" :loading="busy" :data-note="o.note || undefined" :aria-description="o.note ? t('card.decisions.noteRequired') : undefined" :data-test="`card-option-${x.id}-${o.id}`"
              @click="choose(x, o.id)"
            />
          </template>
        </div>
        <div v-if="quiet.length" class="card-options card-options--quiet" @mousedown.prevent>
          <template v-for="o in x.options" :key="o.id">
            <UButton
              v-if="quiet.includes(o.id)" size="lg" class="card-options__btn" color="error" variant="ghost"
              :label="o.label" :loading="busy" :data-note="o.note || undefined" :aria-description="o.note ? t('card.decisions.noteRequired') : undefined" :data-test="`card-option-${x.id}-${o.id}`"
              @click="choose(x, o.id)"
            />
          </template>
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
          <BaseAsk v-if="i === rows.length - 1" v-model:form="ask" :types="types" :steps="steps" />
        </div>
      </div>
    </article>
    <p v-if="going" class="card-ask__carried" data-test="card-carried">
      <template v-if="!carried.diff">
        <button type="button" class="card-link" data-test="card-carried-pieces" @click="emit('carried', 'pieces')">{{ t("card.decisions.carried", { n: carried.pieces }, carried.pieces) }}</button>
      </template>
      <template v-else>
        {{ t("card.decisions.carriedWith") }}
        <template v-if="carried.pieces">
          <button type="button" class="card-link" data-test="card-carried-pieces" @click="emit('carried', 'pieces')">{{ t("card.decisions.carriedPieces", { n: carried.pieces }) }}</button> ·
        </template>
        <button type="button" class="card-link" data-test="card-carried-diff" @click="emit('carried', 'diff')">{{ t("card.decisions.carriedDiff", { n: carried.diff }) }}</button>
      </template>
    </p>
    <BaseNotice v-if="failure" class="card-ask__failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </section>
</template>
