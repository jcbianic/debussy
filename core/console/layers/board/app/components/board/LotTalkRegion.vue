<script setup lang="ts">
// The conversation with a lot's steward, whole (ADR 0104 D3, card 598 T3): given a board and a lot name, it reads who is talked to (`useBoardLotTalk`: the post, the conversation, whether the lot landed, read from the board's lots) and says what the Director writes.
// Three states, all read: a post declared (the conversation), no post (a notice that names `[lots] steward` and leads to the configuration), a lot landed (the conversation is read, the field gives way to Reopen).
const props = defineProps<{ board: string; lot: string; autofocus?: boolean }>();
const { t } = useI18n();
const talk = useBoardLotTalk(() => props.board, () => props.lot);
</script>

<template>
  <section class="lot-talk" data-test="lot-talk" :aria-label="t('board.lotTalk.label')">
    <BaseNotice v-if="talk.unknown.value" tone="info" icon="i-lucide-package" data-test="lot-talk-unknown">{{ t('board.lotTalk.unknown', { name: lot }) }}</BaseNotice>
    <BaseEmpty v-else-if="!talk.loaded.value">{{ t('board.lotTalk.reading') }}</BaseEmpty>
    <div v-else-if="!talk.steward.value" class="lot-talk__nopost" data-test="lot-talk-nopost">
      <h3>{{ t('board.lotTalk.noPostTitle') }}</h3>
      <p>{{ t('board.lotTalk.noPost') }}</p>
      <pre>{{ t('board.lotTalk.sample') }}</pre>
      <NuxtLink :to="boardConfigPath(board)">{{ t('board.lotTalk.configure') }}</NuxtLink>
    </div>
    <SessionConversationRegion
      v-else class="lot-talk__thread" :session="talk.session.value?.id ?? ''" :send="(text: string) => talk.tell(text)" :owner="`lot:${board}:${lot}`"
      :composer="{ surface: 'steward', autofocus, dataTest: 'lot-talk-composer', label: t('board.lotTalk.say'), placeholder: t('board.lotTalk.write', { name: talk.stewardName.value }) }"
    >
      <p class="lot-talk__to" data-test="lot-talk-to">{{ t('board.talkWith.with') }} <b>{{ talk.stewardName.value }}</b></p>
      <template #empty><BaseEmpty>{{ talk.landed.value ? t('board.lotTalk.nothing') : t('board.lotTalk.start') }}</BaseEmpty></template>
      <template v-if="talk.landed.value" #field>
        <p class="lot-talk__landed" data-test="lot-talk-landed">{{ t('board.lotTalk.landed') }} <button type="button" data-test="lot-talk-reopen" :disabled="talk.busy.value" @click="talk.reopen">{{ t('board.lotPage.reopen') }}</button></p>
      </template>
    </SessionConversationRegion>
  </section>
</template>
