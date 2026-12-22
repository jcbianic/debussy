<script setup lang="ts">
// The head of a lot's page (card 598): its name, its state, how many cards it carries, its goal, and the Director's gestures: Atterrir (after a confirmation on the spot), Rouvrir, Objectif
// (the field opens in place). A goal that changes while the page is read is marked, with when it was seen and the former one to unfold (card 635): this screen's alone,
// gone with the page; the journal keeps it. A lot the board does not know is a notice, not an error. Presenter: the region acts; what is being confirmed or edited is only this screen's.
import type { BoardLot } from "../../utils/boardLots";

const props = defineProps<{ board: string; name: string; lot: BoardLot | undefined; busy: boolean; failure: string; clock: () => number; talks?: { open: number; yours: number } }>();
const emit = defineEmits<{ land: [name: string]; reopen: [name: string]; goal: [name: string, goal: string] }>();
const { t } = useI18n();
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
const landing = ref(false);
const editing = ref(false);
const draft = ref("");
const edit = () => { draft.value = props.lot?.goal ?? ""; editing.value = true; };
const saving = ref(false);
const save = () => { if (props.lot) { saving.value = true; emit("goal", props.lot.name, draft.value); } };
// The field closes once the save has succeeded; a refusal keeps it, and the text typed, open.
watch(() => props.busy, (busy) => { if (!busy && saving.value) { saving.value = false; if (!props.failure) editing.value = false; } });
const land = () => { if (props.lot) emit("land", props.lot.name); landing.value = false; };
const open = computed(() => props.lot?.state === "open");
</script>

<template>
  <header v-if="lot" class="board-lothead" data-test="board-lothead">
    <div class="board-lothead__row">
      <h2 class="board-lothead__title" data-test="lot-name">{{ lot.name }}</h2>
      <BasePill :tone="open ? 'ok' : 'neutral'" outline data-test="lot-state">{{ open ? t('board.lots.state.open') : t('board.lots.state.landed') }}</BasePill>
      <span class="num board-lothead__cards" data-test="lot-count">{{ t('board.lotStrip.cards', { n: lot.cards }, lot.cards) }}</span>
      <a v-if="talks?.open" class="board-lothead__talks" href="#lot-talk" :aria-label="t('board.lotPage.toTalks')" data-test="lot-talks">
        <BoardTalkCount kind="open" :n="talks.open" />
        <BoardTalkCount v-if="talks.yours" kind="yours" :n="talks.yours" />
      </a>
      <span class="board-lothead__acts">
        <UButton v-if="open" size="sm" color="neutral" variant="outline" :label="t('board.lotPage.goal')" icon="i-lucide-target" :disabled="busy || editing" data-test="lot-goal-edit" @click="edit" />
        <UButton v-if="open" size="sm" :label="t('board.lots.land')" icon="i-lucide-flag" :disabled="busy || landing" data-test="lot-land" @click="landing = true" />
        <UButton v-else size="sm" :label="t('board.lotPage.reopen')" icon="i-lucide-rotate-ccw" :loading="busy" data-test="lot-reopen" @click="emit('reopen', lot.name)" />
      </span>
    </div>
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
    <BaseNotice v-if="landing" tone="info" icon="i-lucide-flag" data-test="lot-land-ask">
      {{ t('board.lotPage.landAsk', { name: lot.name }) }}
      <UButton size="sm" :label="t('board.lotPage.landConfirm')" :loading="busy" data-test="lot-land-confirm" @click="land" />
      <UButton size="sm" color="neutral" variant="ghost" :label="t('board.lotPage.cancel')" data-test="lot-land-cancel" @click="landing = false" />
    </BaseNotice>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="lot-error">{{ failure }}</BaseNotice>
  </header>
  <BaseNotice v-else tone="info" icon="i-lucide-package" data-test="lot-unknown">
    {{ t('board.lotPage.unknown', { name }) }}
    <NuxtLink :to="boardPath(board)" data-test="lot-unknown-back">{{ t('board.lotPage.backToBoard') }}</NuxtLink>
  </BaseNotice>
</template>
