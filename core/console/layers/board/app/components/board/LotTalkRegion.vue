<script setup lang="ts">
// The conversations with a lot's steward, whole (ADR 0104 D3, card 598 T3, card 635): given a board and a lot name, it reads who is talked to (`useBoardLotTalk`: the post, the conversations, the lot's state, read from the board's lots), lists them and says what the Director writes.
// Three states, all read: a post declared (the list, once there is one, and the conversation chosen), no post (a notice that names `[lots] steward` and leads to the configuration), a lot landed or abandoned (everything is read, the field gives way to Reopen).
const props = defineProps<{ board: string; lot: string; autofocus?: boolean }>();
const { t } = useI18n();
const label = useLabel();
const talk = useBoardLotTalk(() => props.board, () => props.lot);
// A board that says what a lot means has its `[lots]` already: the sample is then the line to add under it.
const { meaning } = useBoardLots(() => props.board);
const unfolded = ref(true);
const panel = useTemplateRef<HTMLElement>("panel");
const begin = async () => {
  talk.begin();
  await nextTick();
  panel.value?.querySelector("textarea")?.focus({ preventScroll: true });
};
</script>

<template>
  <section id="lot-talk" ref="panel" class="lot-talk" data-test="lot-talk" :aria-label="t('board.lotTalk.label')">
    <BaseNotice v-if="talk.unknown.value" tone="info" icon="i-lucide-package" data-test="lot-talk-unknown">{{ t('board.lotTalk.unknown', { name: lot }) }}</BaseNotice>
    <BaseEmpty v-else-if="!talk.loaded.value">{{ t('board.lotTalk.reading') }}</BaseEmpty>
    <div v-else-if="!talk.steward.value" class="lot-talk__nopost" data-test="lot-talk-nopost">
      <h3>{{ t('board.lotTalk.noPostTitle') }}</h3>
      <p>{{ t('board.lotTalk.noPost') }}</p>
      <pre>{{ meaning ? t('board.lotTalk.sampleLine') : t('board.lotTalk.sample') }}</pre>
      <NuxtLink :to="boardConfigPath(board)">{{ t('board.lotTalk.configure') }}</NuxtLink>
    </div>
    <template v-else>
      <BoardTalks
        v-if="talk.conversations.value.length" v-model:archived="talk.archived.value" v-model:unfolded="unfolded" compact :locked="talk.locked.value"
        :conversations="talk.conversations.value" :selected="talk.selected.value" :fresh="talk.fresh.value" :tally="talk.tally.value"
        @pick="talk.pick" @begin="begin" @close="talk.close"
      />
      <BaseNotice v-if="talk.closing.failure.value" tone="bad" role="alert" data-test="lot-talk-error">{{ talk.closing.failure.value }}</BaseNotice>
      <SessionConversationRegion
        class="lot-talk__thread" :owner="`lot:${board}:${lot}`" :session="talk.session.value?.id ?? ''" :send="(text: string) => talk.tell(text)"
        :composer="{ surface: 'steward', autofocus, dataTest: 'lot-talk-composer', label: t('board.lotTalk.say'), placeholder: t('board.lotTalk.write', { name: talk.stewardName.value }) }"
      >
        <template #empty>
          <BaseEmpty>{{ talk.locked.value ? t('board.lotTalk.nothing') : talk.fresh.value && talk.conversations.value.length ? t('board.lotTalk.fresh') : t('board.lotTalk.start') }}</BaseEmpty>
        </template>
        <template v-if="talk.locked.value || talk.closed.value" #field>
          <p v-if="talk.locked.value" class="lot-talk__landed" data-test="lot-talk-landed"><UIcon name="i-lucide-lock" class="icon-m" />{{ t('board.lotTalk.landed', { state: boardLotWord(talk.state.value, { label }) }) }} <button type="button" data-test="lot-talk-reopen" :disabled="talk.busy.value" @click="talk.reopen">{{ t('board.lotPage.reopen') }}</button></p>
          <p v-else class="lot-talk__landed" data-test="lot-talk-closed"><UIcon name="i-lucide-archive" class="icon-m" />{{ t('board.lotTalk.closed') }}</p>
        </template>
      </SessionConversationRegion>
    </template>
  </section>
</template>
