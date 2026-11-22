<script setup lang="ts">
// The decisions a card awaits, as its board names them, held at the foot of its page: each says on which deposits it is taken (a
// click opens their tab, `open`), since when it awaits, and offers its options (a green one opens the way, the others go back to its
// handler with their note). An option that asks for a note is chosen once it is written, and then is the main button, the green one stepping back. The card computes what it awaits;
// this draws it and says what was chosen, with what the Director asks for the next step (BaseAsk: the artifacts its step makes demandable, required or optional).
// The band stays on screen when the page has scrolled, so it says first whose decisions they are: one line of pills (its board, its
// number, its state, the decision and how long it has awaited), then the card's title, large. Its buttons are as tall as the note they answer.
import type { CardAwaited, CardChoice, CardView } from "../../utils/cards";

const props = withDefaults(
  defineProps<{ decisions: readonly CardAwaited[]; busy: boolean; failure: string; types?: readonly { id: string; label: string }[]; steps?: readonly { state: string; label: string; demandable: readonly string[] }[]; card: Pick<CardView, "id" | "title" | "state">; boardIcon?: string; boardName?: string }>(),
  { types: () => [], steps: () => [], boardIcon: "", boardName: "" },
);
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const emit = defineEmits<{ decide: [choice: CardChoice]; open: [type: string] }>();
const notes = ref<Record<string, string>>({});
const files = ref<Record<string, File[]>>({});   // what goes with each note
const ask = ref(emptyAsk());
function choose(decision: string, option: string) {
  const asked = askBody(ask.value);
  emit("decide", { decision, option, note: (notes.value[decision] ?? "").trim(), ...((files.value[decision] ?? []).length ? { files: files.value[decision] } : {}), ...(asked ? { ask: asked } : {}) });
  notes.value = { ...notes.value, [decision]: "" };
  files.value = { ...files.value, [decision]: [] };
  ask.value = emptyAsk();
}
/** Ctrl/Cmd+Enter in a note takes the option the button highlights, when it may be chosen. */
function primary(x: CardAwaited) {
  const o = x.options.find((o) => o.id === cardPrimary(x.options, notes.value[x.id] ?? ""));
  if (o && !props.busy && cardCanChoose(o, notes.value[x.id] ?? "")) choose(x.id, o.id);
}
</script>

<template>
  <section class="card-ask" :aria-label="t('card.decisions.label')" data-test="card-decisions">
    <div class="card-ask__head" data-test="card-decisions-card">
      <div class="card-ask__pills">
        <span v-if="boardName || boardIcon" class="card-ask__pill" data-test="card-decisions-board"><UIcon v-if="boardIcon" :name="cardBoardIcon(boardIcon)" />{{ boardName }}</span>
        <span class="card-ask__pill num" data-test="card-decisions-id">{{ t("card.page.number", { id: card.id }) }}</span>
        <span v-if="card.state" class="card-ask__pill card-ask__pill--state" data-test="card-decisions-state">{{ card.state }}</span>
        <template v-for="x in decisions" :key="x.id">
          <span class="card-decision-title" :data-decision-label="x.id">
            <UIcon name="i-lucide-gavel" />
            <b>{{ x.label }}</b>
            <small v-if="x.deposits.length">{{ t("card.decisions.on") }}
              <button v-for="d in x.deposits" :key="d.id" type="button" class="card-link card-decision__on" @click="emit('open', d.type)">{{ d.name }}</button>
            </small>
            <small v-else-if="x.on.length">{{ t("card.decisions.onThese", { names: x.on.join(", ") }) }}</small>
            <small v-if="x.since" class="num" data-test="card-decision-since">· {{ t("card.decisions.since", { time: lasting(x.waiting) }) }}</small>
          </span>
        </template>
      </div>
      <h2 class="card-ask__title" data-test="card-decisions-title">{{ card.title }}</h2>
    </div>
    <article v-for="x in decisions" :key="x.id" class="card-decision" :data-decision="x.id">
      <div class="card-decision__act">
        <div class="card-decision__note">
          <BaseComposer surface="decision-note" :about="`card:${card.id}`" :model-value="notes[x.id] ?? ''" mode="form" :placeholder="t('card.decisions.note')" :data-test="`card-note-${x.id}`" :files="files[x.id] ?? []" @update:model-value="(v) => (notes[x.id] = v)" @update:files="(f) => (files[x.id] = f ?? [])" @submit="primary(x)" />
          <small v-if="cardNoteHint(x.options, notes[x.id] ?? '', tongue)" class="card-decision__hint" :data-test="`card-note-hint-${x.id}`">{{ cardNoteHint(x.options, notes[x.id] ?? "", tongue) }}</small>
        </div>
        <div class="card-options">
          <UButton
            v-for="o in x.options" :key="o.id" size="xl" class="card-options__btn" :color="o.id === cardPrimary(x.options, notes[x.id] ?? '') ? 'primary' : 'neutral'" :variant="o.id === cardPrimary(x.options, notes[x.id] ?? '') ? 'solid' : 'outline'"
            :label="o.label" :loading="busy" :disabled="!cardCanChoose(o, notes[x.id] ?? '')" :data-note="o.note || undefined" :data-test="`card-option-${x.id}-${o.id}`"
            @click="choose(x.id, o.id)"
          />
        </div>
      </div>
    </article>
    <BaseAsk v-model:form="ask" :types="types" :steps="steps" />
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </section>
</template>
