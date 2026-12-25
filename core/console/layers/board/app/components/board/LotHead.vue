<script setup lang="ts">
// The head of a lot's page (card 598): its name, its state, how many cards it carries, its goal, what the board says a lot means (unfolded while « Atterrir » is asked), and the Director's gestures: Atterrir and Abandonner (after a confirmation on the spot), Rouvrir, Objectif
// (the field opens in place). A goal that changes while the page is read is marked, with when it was seen and the former one to unfold (card 635): this screen's alone,
// gone with the page; the journal keeps it. Renommer (card 663) changes the name in place, in the three states; while it is typed a sentence says what follows the name (card 665),
// once the post is read (`steward`: its agent, empty for none), and a steward not told is said under the new name (`untold`). A lot the board does not know is a notice, not an error. Presenter: the region acts; what is being confirmed or edited is only this screen's.
import type { BoardLot } from "../../utils/boardLots";

const props = defineProps<{ board: string; name: string; lot: BoardLot | undefined; read: boolean; lots: readonly BoardLot[]; meaning: string; busy: boolean; failure: string; clock: () => number; talks?: { open: number; yours: number }; steward?: string; untold?: string }>();
const emit = defineEmits<{ land: [name: string]; abandon: [name: string]; reopen: [name: string]; goal: [name: string, goal: string]; rename: [name: string, to: string] }>();
const { t } = useI18n();
const label = useLabel();
const refuse = (text: string) => boardLotRefusal(text, props.lots, props.lot?.name ?? "", { t, label });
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
const editing = ref(false);
const draft = ref("");
const saving = ref(false);
const root = useTemplateRef<HTMLElement>("root");
const focusOn = async (test: string) => { await nextTick(); root.value?.querySelector<HTMLElement>(`[data-test=${test}]`)?.focus(); };
const ask = (gesture: Gesture) => { asking.value = gesture; void focusOn(`lot-${gesture}-cancel`); };
const cancel = () => { const back = asking.value; if (!back) return; asking.value = ""; void focusOn(`lot-${back}`); };
const renaming = ref(false);
// The rename's failure is said under its field, not a second time below the head; another gesture sent takes the notice back.
const renamed = ref(false);
// The name just given is lit once, as a goal that moved is.
const given = ref("");
const rename = (to: string) => { if (props.lot) { renamed.value = true; given.value = to; emit("rename", props.lot.name, to); } };
// Another lot under the same head (the page is kept): nothing asked or typed for the former one stands. A rename that goes changes the name too: its field closes itself.
watch(() => props.name, () => { asking.value = ""; sent.value = ""; editing.value = false; saving.value = false; if (!props.busy) renaming.value = false; });
// Put away elsewhere while the question is shown: there is nothing left to confirm.
watch(() => props.lot?.state, (state) => { if (state !== "open") asking.value = ""; });
const edit = () => { draft.value = props.lot?.goal ?? ""; editing.value = true; };
const save = () => { if (props.lot) { renamed.value = false; saving.value = true; emit("goal", props.lot.name, draft.value); } };
// The field closes once the save has succeeded; a refusal keeps it, and the text typed, open.
watch(() => props.busy, (busy) => { if (!busy && saving.value) { saving.value = false; if (!props.failure) editing.value = false; } });
const confirm = () => {
  const gesture = asking.value;
  if (!props.lot || !gesture) return;
  sent.value = gesture;
  renamed.value = false;
  asking.value = "";
  if (gesture === "land") emit("land", props.lot.name); else emit("abandon", props.lot.name);
};
const reopen = () => { if (props.lot) { renamed.value = false; sent.value = "reopen"; emit("reopen", props.lot.name); } };
watch(() => props.busy, (busy) => {
  if (busy || !sent.value) return;
  const done = sent.value;
  sent.value = "";
  const back = done === "reopen" ? "reopen" : done;
  const next = done === "reopen" ? "abandon" : "reopen";
  void focusOn(`lot-${props.failure ? back : next}`);
});
const open = computed(() => props.lot?.state === "open");
const follows = computed(() => {
  if (props.steward === undefined) return "";
  if (!props.steward) return t("board.lotPage.rename.noSteward");
  if (open.value) return t("board.lotPage.rename.aligns");
  return props.lot?.state === "landed" ? t("board.lotPage.rename.quietLanded") : t("board.lotPage.rename.quietAbandoned");
});
</script>

<template>
  <header v-if="lot" ref="root" class="board-lothead" data-test="board-lothead" @keydown.esc="cancel">
    <div class="board-lothead__row">
      <BaseRename
        v-model:editing="renaming" class="board-lothead__name" :value="lot.name" :busy="busy" :failure="failure" :disabled="busy || editing || !!asking" :max="BOARD_LOT_MAX" :refuse="refuse" :tidy="boardLotTidy" data-test="lot-rename"
        :words="{ rename: t('board.lotPage.rename.rename'), field: t('board.lotPage.rename.field'), save: t('board.lotPage.rename.save'), cancel: t('board.lotPage.cancel') }" @rename="rename"
      >
        <h2 class="board-lothead__title" :data-new="given === lot.name ? '' : undefined" data-test="lot-name">{{ lot.name }}</h2>
      </BaseRename>
      <BasePill :tone="open ? 'ok' : 'neutral'" outline data-test="lot-state">{{ boardLotWord(lot.state, { label }) }}</BasePill>
      <span class="num board-lothead__cards" data-test="lot-count">{{ t('board.lotStrip.cards', { n: lot.cards }, lot.cards) }}</span>
      <a v-if="talks?.open" class="board-lothead__talks" href="#lot-talk" :aria-label="t('board.lotPage.toTalks')" data-test="lot-talks">
        <BoardTalkCount kind="open" :n="talks.open" />
        <BoardTalkCount v-if="talks.yours" kind="yours" :n="talks.yours" />
      </a>
      <span v-if="!renaming" class="board-lothead__acts">
        <UButton v-if="open" size="sm" color="neutral" variant="outline" :label="t('board.lotPage.goal')" icon="i-lucide-target" :disabled="busy || editing" data-test="lot-goal-edit" @click="edit" />
        <UButton v-if="open" size="sm" color="neutral" variant="outline" :label="t('board.lotPage.abandon')" icon="i-lucide-flag-off" :disabled="busy || !!asking" data-test="lot-abandon" @click="ask('abandon')" />
        <UButton v-if="open" size="sm" :label="t('board.lots.land')" icon="i-lucide-flag" :disabled="busy || !!asking" data-test="lot-land" @click="ask('land')" />
        <UButton v-else size="sm" :label="t('board.lotPage.reopen')" icon="i-lucide-rotate-ccw" :loading="busy" data-test="lot-reopen" @click="reopen" />
      </span>
    </div>
    <p v-if="renaming && follows" class="board-lothead__follows" data-test="lot-rename-said">{{ follows }}</p>
    <BaseNotice v-if="untold" tone="bad" icon="i-lucide-message-circle-off" data-test="lot-untold">{{ t('board.lotPage.rename.untold', { why: untold }) }}</BaseNotice>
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
      <BaseClamp :whole="asking === 'land' || renaming"><BaseMarkdown :text="meaning" /></BaseClamp>
    </section>
    <BaseNotice v-if="asking" tone="info" :icon="asking === 'land' ? 'i-lucide-flag' : 'i-lucide-flag-off'" :data-test="`lot-${asking}-ask`">
      <span class="board-lothead__asked">{{ asking === 'land' ? t('board.lotPage.landAsk', { name: lot.name }) : t('board.lotPage.abandonAsk', { name: lot.name }) }}</span>
      <span class="board-lothead__acts">
        <UButton size="sm" :label="asking === 'land' ? t('board.lotPage.landConfirm') : t('board.lotPage.abandon')" :disabled="busy" :data-test="`lot-${asking}-confirm`" @click="confirm" />
        <UButton size="sm" color="neutral" variant="ghost" :label="t('board.lotPage.cancel')" :data-test="`lot-${asking}-cancel`" @click="cancel" />
      </span>
    </BaseNotice>
    <BaseNotice v-if="failure && !renamed" tone="bad" icon="i-lucide-circle-alert" data-test="lot-error">{{ failure }}</BaseNotice>
  </header>
  <BaseNotice v-else-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="lot-error">{{ failure }}</BaseNotice>
  <BaseNotice v-else-if="read" tone="info" icon="i-lucide-package" data-test="lot-unknown">
    {{ t('board.lotPage.unknown', { name }) }}
    <NuxtLink :to="boardPath(board)" data-test="lot-unknown-back">{{ t('board.lotPage.backToBoard') }}</NuxtLink>
  </BaseNotice>
</template>
