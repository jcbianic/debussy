<script setup lang="ts">
// The Director's conversation with an agent, in a panel (ADR 0049, 0050), drawn by any page that holds a conversation: a drawer around
// `SessionTalkPane`, which draws the conversations, the chat and the composer and takes the same props and models. The dialog's own `title`
// is hidden: it is the dialog's accessible name. Presenter: the page reads the conversation.
import type { Persona } from "~/utils/persona";
import type { TalkHeadRow } from "../../utils/talkHead";

defineProps<{
  title: string; conversations: (TalkHeadRow & { name: string })[]; session: { id: string; name: string } | null; selected: string; fresh: boolean;
  chat: Chat | null; now: number; busy: boolean; failure: string; persona: Persona | null; agentTo: string; retitleFailure: string;
  context?: string; speech?: string; placeholder?: string; start?: string; freshLabel?: string; bar?: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });
defineEmits<{ tell: []; pick: [name: string]; begin: []; retitle: [title: string] }>();
</script>

<template>
  <USlideover v-model:open="open" :title="title" :ui="{ content: 'talk' }">
    <template #content="{ close }">
      <SessionTalkPane v-bind="$props" v-model:message="message" v-model:files="files" @tell="$emit('tell')" @pick="$emit('pick', $event)" @begin="$emit('begin')" @retitle="$emit('retitle', $event)" @dismiss="close" />
    </template>
  </USlideover>
</template>
