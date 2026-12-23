<script setup lang="ts">
// under the header of a session that failed: what its last run said, when, and what to do; nothing for any other session
import type { Chat } from "../../utils/chat";
import type { SessionStatus } from "../../utils/sessions";

const props = defineProps<{ status: SessionStatus; chat: Chat; clock: () => number }>();
const { shortTime } = useFormat();
const failure = computed(() => (props.status === "failed" ? chatFailure(props.chat.last) : null));
const when = computed(() => (failure.value ? shortTime(failure.value.at, props.clock()) : ""));   // the hour alone the day it is read
</script>

<template>
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-x" data-test="session-failure">{{ failure.why ? $t('session.failure.said', { when, why: failure.why }) : $t('session.failure.silent', { when }) }}</BaseNotice>
</template>
