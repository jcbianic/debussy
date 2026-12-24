<script setup lang="ts">
// What leads a card's bar: « Échange », then the session that holds the card. `waits`: a question waits there, marked where the rail that says it is not drawn (the stylesheet). With none, the `mark` slot takes what only the page knows (a message not read).
import { type CardDetail, CARD_TALK_TAB } from "../../utils/cards.ts";

defineProps<{ tab: string; handler?: CardDetail["handler"]; waits?: boolean }>();
const emit = defineEmits<{ tab: [tab: string] }>();
const { t } = useI18n();
</script>

<template>
  <div class="card-artifact-bar__lead">
    <UButton :title="t('card.tabs.talkTitle')" icon="i-lucide-messages-square" size="xs" color="neutral" :variant="tab === CARD_TALK_TAB ? 'solid' : 'outline'" :aria-pressed="tab === CARD_TALK_TAB" data-test="card-bar-talk" :data-tab="CARD_TALK_TAB" @click="emit('tab', CARD_TALK_TAB)">
      {{ t("card.tabs.talk") }}<span v-if="waits" class="card-artifact-bar__wait" data-test="card-bar-waits"><span class="sr-only">{{ t("card.bar.awaits") }}</span></span><slot v-else name="mark" />
    </UButton>
    <SessionLink v-if="handler" :session="handler" class="card-artifact-bar__session" data-test="card-course-session" />
    <small v-else class="card-artifact-bar__session" data-test="card-course-no-session">{{ t("card.course.noSession") }}</small>
  </div>
</template>
