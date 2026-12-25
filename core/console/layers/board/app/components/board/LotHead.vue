<script setup lang="ts">
// The head of a lot's page (card 598): its name, its state, how many cards it carries, its goal, what the board says a lot means (unfolded while « Atterrir » is asked), and the Director's gestures: Renommer (card 665: the field opens under the name, what the screen knows is refused as it is typed, the server's refusal is said there), Atterrir and Abandonner (after a confirmation on the spot), Rouvrir, Objectif
// (the field opens in place). A goal that changes while the page is read is marked, with when it was seen and the former one to unfold (card 635): this screen's alone,
// gone with the page; the journal keeps it. A lot the board does not know is a notice, not an error. Presenter: the region acts; what is being confirmed or edited is only this screen's.
import type { BoardLot } from "../../utils/boardLots";

// `lots` are the board's (a name taken is refused here); `post`, whether a lot's steward is declared, unknown until read.
const props = defineProps<{ board: string; name: string; lot: BoardLot | undefined; lots: readonly BoardLot[]; post: boolean | undefined; meaning: string; busy: boolean; failure: string; clock: () => number; talks?: { open: number; yours: number } }>();
const emit = defineEmits<{ land: [name: string]; abandon: [name: string]; reopen: [name: string]; goal: [name: string, goal: string]; rename: [name: string, to: string]; dismiss: [] }>();
const { t } = useI18n();
const label = useLabel();
const { hour } = useFormat();
const changed = ref<{ name: string; at: string; former: string } | null>(null);
const unfolded = ref(false);
watch(() => props.lot, (now, before) => {
  if (now && before && now.name === before.name && now.goal !== before.goal) {
    changed.value = { name: now.name, at: new Date(props.clock()).toISOString(), former: before.goal };
    unfolded.value = false;
  }
});
const was = computed(() => (changed.value?.name === props.lot?.name ? changed.value : null));
// The two gestures that put a lot away share one confirmation. It takes the focus on « Annuler »; refused or cancelled, the button clicked has it back; done, the
// button that undoes has it (the one clicked is gone). `sent` is the gesture whose answer is awaited.
type Gesture = "land" | "abandon";
const asking = ref<Gesture | "">("");
const sent = ref<Gesture | "reopen" | "">("");
const root = useTemplateRef<HTMLElement>("root");
const focusOn = async (test: string) => { await nextTick(); root.value?.querySelector<HTMLElement>(`[data-test=${test}]`)?.focus(); };
const ask = (gesture: Gesture) => { asking.value = gesture; void focusOn(`lot-${gesture}-cancel`); };
const cancel = () => { if (renaming.value) { leave(); return; } const back = asking.value; if (!back) return; asking.value = ""; void focusOn(`lot-${back}`); };
// Put away elsewhere while the question is shown: there is nothing left to confirm.
watch(() => props.lot?.state, (state) => {
  if (state !== "open") asking.value = "";
  if (state && state !== "open") renaming.value = false;   // no state: the lot not yet found under its new name
});
const editing = ref(false);
const draft = ref("");
const edit = () => { draft.value = props.lot?.goal ?? ""; editing.value = true; };
const saving = ref(false);
const save = () => { if (props.lot) { saving.value = true; emit("goal", props.lot.name, draft.value); } };
// The field closes once the save has succeeded; a refusal keeps it, and the text typed, open.
watch(() => props.busy, (busy) => { if (!busy && saving.value) { saving.value = false; if (!props.failure) editing.value = false; } });
const confirm = () => {
  const gesture = asking.value;
  if (!props.lot || !gesture) return;
  sent.value = gesture;
  asking.value = "";
  if (gesture === "land") emit("land", props.lot.name); else emit("abandon", props.lot.name);
};
const reopen = () => { if (props.lot) { sent.value = "reopen"; emit("reopen", props.lot.name); } };
watch(() => props.busy, (busy) => {
  if (busy || !sent.value) return;
  const done = sent.value;
  sent.value = "";
  const back = done === "reopen" ? "reopen" : done;
  const next = done === "reopen" ? "abandon" : "reopen";
  void focusOn(`lot-${props.failure ? back : next}`);
});
const open = computed(() => props.lot?.state === "open");
// Renaming: `sending` holds the two names while the answer is awaited. The form closes when it has come, not when the name changes, which may happen first.
const renaming = ref(false);
const typed = ref("");
const sending = ref<{ from: string; to: string } | null>(null);
const to = computed(() => typed.value.trim());
const why = computed(() => {
  if (to.value.includes("/")) return t("board.lotPage.renameSlash");
  const other = boardLotNamed(props.lots, to.value);
  if (!other || other.name === props.lot?.name) return "";
  return other.state === "open"
    ? t("board.lotPage.renameTaken", { name: other.name, cards: t("board.lotStrip.cards", { n: other.cards }, other.cards) })
    : t("board.lotPage.renameFiled", { name: other.name, state: boardLotWord(other.state, { label }) });
});
const ready = computed(() => props.post !== undefined && !why.value && !!to.value && to.value !== props.lot?.name);
const field = async () => { await nextTick(); return root.value?.querySelector<HTMLInputElement>("[data-test=lot-rename-field]"); };
const rename = async () => {
  typed.value = props.lot?.name ?? "";
  renaming.value = true;
  emit("dismiss");
  const input = await field();
  input?.focus();
  input?.select();
};
const leave = () => { if (sending.value) return; renaming.value = false; emit("dismiss"); void focusOn("lot-rename"); };
const type = (value: string | number) => { typed.value = String(value); emit("dismiss"); };
const submit = () => {
  if (!props.lot || !ready.value || props.busy) return;
  sending.value = { from: props.lot.name, to: to.value };
  emit("rename", props.lot.name, to.value);
};
// The new name, lit for two seconds.
const lit = ref("");
let dim: ReturnType<typeof setTimeout> | undefined;
onBeforeUnmount(() => clearTimeout(dim));
watch(() => props.busy, async (busy) => {
  const done = sending.value;
  if (busy || !done) return;
  sending.value = null;
  if (props.failure) { (await field())?.focus(); return; }
  renaming.value = false;
  lit.value = done.to;
  clearTimeout(dim);
  dim = setTimeout(() => { lit.value = ""; }, 2400);
  void focusOn("lot-rename");
});
// Another lot on the same page (it is keyed by the board) starts clean; the two names of a rename under way are the same lot.
watch(() => props.name, (name) => {
  if (name === sending.value?.from || name === sending.value?.to) return;
  asking.value = ""; sent.value = ""; editing.value = false; saving.value = false; renaming.value = false; sending.value = null; lit.value = "";
});
</script>

<template>
  <header v-if="lot" ref="root" class="board-lothead" data-test="board-lothead" @keydown.esc="cancel">
    <div class="board-lothead__row">
      <h2 class="board-lothead__title" data-test="lot-name"><span v-if="lit === lot.name" data-new>{{ lot.name }}</span><template v-else>{{ lot.name }}</template></h2>
      <BasePill :tone="open ? 'ok' : 'neutral'" outline data-test="lot-state">{{ boardLotWord(lot.state, { label }) }}</BasePill>
      <span class="num board-lothead__cards" data-test="lot-count">{{ t('board.lotStrip.cards', { n: lot.cards }, lot.cards) }}</span>
      <a v-if="talks?.open" class="board-lothead__talks" href="#lot-talk" :aria-label="t('board.lotPage.toTalks')" data-test="lot-talks">
        <BoardTalkCount kind="open" :n="talks.open" />
        <BoardTalkCount v-if="talks.yours" kind="yours" :n="talks.yours" />
      </a>
      <span class="board-lothead__acts">
        <UButton v-if="open" size="sm" color="neutral" variant="outline" :label="t('board.lotPage.rename')" icon="i-lucide-pencil" :disabled="busy || editing || !!asking || renaming" data-test="lot-rename" @click="rename" />
        <UButton v-if="open" size="sm" color="neutral" variant="outline" :label="t('board.lotPage.goal')" icon="i-lucide-target" :disabled="busy || editing || renaming" data-test="lot-goal-edit" @click="edit" />
        <UButton v-if="open" size="sm" color="neutral" variant="outline" :label="t('board.lotPage.abandon')" icon="i-lucide-flag-off" :disabled="busy || !!asking || renaming" data-test="lot-abandon" @click="ask('abandon')" />
        <UButton v-if="open" size="sm" :label="t('board.lots.land')" icon="i-lucide-flag" :disabled="busy || !!asking || renaming" data-test="lot-land" @click="ask('land')" />
        <UButton v-else size="sm" :label="t('board.lotPage.reopen')" icon="i-lucide-rotate-ccw" :loading="busy" data-test="lot-reopen" @click="reopen" />
      </span>
    </div>
    <form v-if="renaming" class="board-lothead__rename" data-test="lot-rename-form" @submit.prevent="submit">
      <UInput :model-value="typed" size="sm" autocomplete="off" maxlength="40" :readonly="!!sending" :aria-label="t('board.lotPage.renameLabel')" :aria-invalid="why ? 'true' : 'false'" aria-describedby="lot-rename-why lot-rename-kept" data-test="lot-rename-field" @update:model-value="type" />
      <span class="board-lothead__acts">
        <UButton type="submit" size="sm" :label="t('board.lotPage.rename')" :loading="!!sending" :disabled="!ready || busy" data-test="lot-rename-save" />
        <UButton size="sm" color="neutral" variant="ghost" :label="t('board.lotPage.cancel')" :disabled="!!sending" data-test="lot-rename-cancel" @click="leave" />
      </span>
      <small v-if="post === false" id="lot-rename-kept">{{ t('board.lotPage.renameAlone') }}</small>
      <div id="lot-rename-why" data-test="lot-rename-why">
        <BaseNotice v-if="why" tone="warn" icon="i-lucide-circle-alert">{{ why }}</BaseNotice>
        <BaseNotice v-else-if="failure && !sending" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
      </div>
    </form>
    <form v-if="editing" class="board-lothead__edit" data-test="lot-goal-form" @submit.prevent="save">
      <BaseComposer v-model="draft" surface="capture" mode="form" optional :placeholder="t('board.lots.goalPlaceholder')" :aria-label="t('board.lots.goalLabel')" data-test="lot-goal-field" @submit="save" />
      <span><UButton type="submit" size="sm" :label="t('board.lotPage.save')" :loading="busy" data-test="lot-goal-save" /> <UButton size="sm" color="neutral" variant="ghost" :label="t('board.lotPage.cancel')" data-test="lot-goal-cancel" @click="editing = false" /></span>
    </form>
    <p v-else-if="lot.goal" :key="lot.goal" class="board-lothead__goal" :data-new="was ? '' : undefined" data-test="lot-goal">{{ lot.goal }}</p>
    <p v-else class="board-lothead__goal board-none" data-test="lot-goal-none">{{ t('board.lotPage.goalNone') }}</p>
    <div v-if="was && !editing" class="board-lothead__was" data-test="lot-goal-was">
      <span>{{ t('board.lotPage.changedAt', { at: hour(was.at) }) }}</span>
      <button type="button" :aria-expanded="unfolded" data-test="lot-goal-unfold" @click="unfolded = !unfolded"><UIcon :name="unfolded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" />{{ t('board.lotPage.before') }}</button>
      <p v-if="unfolded" data-test="lot-goal-before">{{ was.former || t('board.lotPage.goalNone') }}</p>
    </div>
    <section v-if="meaning" class="board-lothead__meaning" :aria-label="t('board.lotPage.meaning')" data-test="lot-meaning">
      <span class="board-lothead__meaning-icon" :title="t('board.lotPage.meaningFrom')"><UIcon name="i-lucide-book-open-text" /></span>
      <BaseClamp :whole="asking === 'land'"><BaseMarkdown :text="meaning" /></BaseClamp>
    </section>
    <BaseNotice v-if="asking" tone="info" :icon="asking === 'land' ? 'i-lucide-flag' : 'i-lucide-flag-off'" :data-test="`lot-${asking}-ask`">
      <span class="board-lothead__asked">{{ asking === 'land' ? t('board.lotPage.landAsk', { name: lot.name }) : t('board.lotPage.abandonAsk', { name: lot.name }) }}</span>
      <span class="board-lothead__acts">
        <UButton size="sm" :label="asking === 'land' ? t('board.lotPage.landConfirm') : t('board.lotPage.abandon')" :disabled="busy" :data-test="`lot-${asking}-confirm`" @click="confirm" />
        <UButton size="sm" color="neutral" variant="ghost" :label="t('board.lotPage.cancel')" :data-test="`lot-${asking}-cancel`" @click="cancel" />
      </span>
    </BaseNotice>
    <BaseNotice v-if="failure && !renaming" tone="bad" icon="i-lucide-circle-alert" data-test="lot-error">{{ failure }}</BaseNotice>
  </header>
  <BaseNotice v-else tone="info" icon="i-lucide-package" data-test="lot-unknown">
    {{ t('board.lotPage.unknown', { name }) }}
    <NuxtLink :to="boardPath(board)" data-test="lot-unknown-back">{{ t('board.lotPage.backToBoard') }}</NuxtLink>
  </BaseNotice>
</template>
