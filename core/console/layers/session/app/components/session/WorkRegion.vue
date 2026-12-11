<script setup lang="ts">
// The steps of a session's latest run, unfolded (card 453, ADR 0104 D3): given the id of the session, it reads its conversation (`useSessionConversation`: the keys `session-<id>` and
// `session-trace-<id>`, the trace read again while the run goes) and draws the work of the last run with the run's own presenter (`SessionWork`), the whole text of a cut step read on a click.
// An empty id reads nothing and draws nothing.
const props = defineProps<{ session: string }>();
const { chat } = useSessionConversation(() => props.session);
const verbatim = useChatVerbatim(() => props.session, () => chat.value);
const last = computed(() => chat.value?.last ?? null);
</script>

<template>
  <SessionWork v-if="last" :steps="last.steps" :live="last.live" :n="last.n" :reads="verbatim.reads" open @unfold="verbatim.read" @retry="verbatim.retry" />
</template>
