<script setup lang="ts">
// The panel that reads a thread (the Home's threads), drawn by the layout over any page: a drawer around `SessionThreadPane`, which takes the same props. The dialog's own `title` is
// hidden: it is the dialog's accessible name. Presenter: the layout reads the session (`useSessionThread`).
import type { Persona } from "~/utils/persona";

defineProps<{ title: string; session: string; chat: Chat | null; error: boolean; clock: () => number; persona: Persona | null }>();
const open = defineModel<boolean>("open", { required: true });
</script>

<template>
  <USlideover v-model:open="open" :title="title" :ui="{ content: 'talk' }">
    <template #content="{ close }">
      <SessionThreadPane :title="title" :session="session" :chat="chat" :error="error" :now="clock()" :persona="persona" @hide="close"><template v-if="$slots.nav" #nav><slot name="nav" /></template><template v-if="$slots.actions" #actions><slot name="actions" /></template><template v-if="$slots.footer" #footer><slot name="footer" /></template><template v-if="$slots.default" #default><slot /></template></SessionThreadPane>
    </template>
  </USlideover>
</template>
