<script setup lang="ts">
const props = defineProps<{ session: string }>();
const { chat } = useSessionConversation(() => props.session);
const verbatim = useChatVerbatim(() => props.session, () => chat.value);
const last = computed(() => chat.value?.last ?? null);
</script>

<template>
  <SessionWork v-if="last" :steps="last.steps" :live="last.live" :n="last.n" :reads="verbatim.reads" open @unfold="verbatim.read" @retry="verbatim.retry" />
</template>
