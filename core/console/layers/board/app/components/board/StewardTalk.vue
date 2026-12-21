<script setup lang="ts">
import type { BoardStewardState } from "../../utils/boardStewards";

defineProps<{ entry: BoardStewardState; target: string; session: { id: string; name: string } | null }>();
const { t } = useI18n();
defineEmits<{ choose: [name: string]; draft: [writing: boolean] }>();
</script>

<template>
  <div class="steward-talk" data-test="steward-talk">
    <div v-if="!session" class="steward-talk__start">
      <p v-if="entry.kind === 'task' && entry.keepers.length > 1" class="steward-talk__to" data-test="steward-talk-to">
        {{ t('board.talkWith.with') }} <button v-for="k in entry.keepers" :key="k.name" type="button" :aria-pressed="k.name === target" @click="$emit('choose', k.name)">{{ k.name }}</button>
      </p>
      <BaseEmpty>{{ t('board.talkWith.nobody') }}</BaseEmpty>
    </div>
    <SessionConversationRegion
      v-else class="steward-talk" :session="session.id"
      :composer="{ surface: 'steward', dataTest: 'steward-talk-composer', label: t('board.talkWith.say'), placeholder: t('board.talkWith.write'), files: true }" @draft="$emit('draft', $event)"
    >
      <p v-if="entry.kind === 'task' && entry.keepers.length > 1" class="steward-talk__to" data-test="steward-talk-to">
        {{ t('board.talkWith.with') }} <button v-for="k in entry.keepers" :key="k.name" type="button" :aria-pressed="k.name === target" @click="$emit('choose', k.name)">{{ k.name }}</button>
      </p>
      <p v-else class="steward-talk__to" data-test="steward-talk-to">{{ t('board.talkWith.with') }} <b>{{ session.name }}</b></p>
      <template #empty><BaseEmpty>{{ t('board.talkWith.reading') }}</BaseEmpty></template>
    </SessionConversationRegion>
  </div>
</template>
