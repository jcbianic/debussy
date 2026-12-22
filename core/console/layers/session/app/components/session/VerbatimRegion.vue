<script setup lang="ts">
// whoever draws a thread without a region of its own (a page, a panel, an inspector) wraps its chat in this one
import type { Chat } from "../../utils/chat";

const props = defineProps<{ session: string; chat: Chat | null }>();
const verbatim = useChatVerbatim(() => props.session, () => props.chat);
</script>

<template>
  <slot :reads="verbatim.reads" :read="verbatim.read" :retry="verbatim.retry" />
</template>
