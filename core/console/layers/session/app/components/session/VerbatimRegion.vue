<script setup lang="ts">
// The region of the whole text of a conversation's steps (ADR 0104 D3, ticket 341): given the id of the session and the chat drawn of it, it reads a step when it is asked
// (`read`, a click), once, and again when what the light view says of the step has changed (`useChatVerbatim`), and gives `reads`, `read` and `retry` to its slot, which
// puts them on `SessionChat` (`:reads`, `@unfold`, `@retry`). Whoever draws a thread without a region of its own (a page, a panel, an inspector) wraps its chat in this one.
import type { Chat } from "../../utils/chat";

const props = defineProps<{ session: string; chat: Chat | null }>();
const verbatim = useChatVerbatim(() => props.session, () => props.chat);
</script>

<template>
  <slot :reads="verbatim.reads" :read="verbatim.read" :retry="verbatim.retry" />
</template>
