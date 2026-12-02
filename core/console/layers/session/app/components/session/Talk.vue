<script setup lang="ts">
// The Director's conversation with an agent, in a panel (ADR 0049, 0050), drawn by any page that holds a conversation: a drawer around
// `SessionTalkPane`, which draws the conversations and the conversation (its region) and takes the same props. The dialog's own `title`
// is hidden: it is the dialog's accessible name. Presenter: the page chooses the thread.
import type { Persona } from "~/utils/persona";
import type { TalkHeadRow } from "../../utils/talkHead";

defineProps<{
  title: string; conversations: (TalkHeadRow & { name: string })[]; session: { id: string; name: string } | null; selected: string; fresh: boolean;
  persona: Persona | null; agentTo: string; send?: (text: string, files: File[]) => Promise<unknown>; files?: boolean;
  context?: string; speech?: string; placeholder?: string; start?: string; freshLabel?: string; bar?: string;
}>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ pick: [name: string]; begin: []; retitled: [] }>();
</script>

<template>
  <USlideover v-model:open="open" :title="title" :ui="{ content: 'talk' }">
    <template #content="{ close }">
      <SessionTalkPane v-bind="$props" @pick="$emit('pick', $event)" @begin="$emit('begin')" @retitled="$emit('retitled')" @dismiss="close" />
    </template>
  </USlideover>
</template>
