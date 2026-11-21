<script setup lang="ts">
// The conversation with a steward, in its panel: who is talked to (for a task steward, a keeper among its keepers), what was said and done run by
// run (the Session layer's chat), what to say below. Presenter: the page reads the conversation and says the message.
import type { BoardStewardState } from "../../utils/boardStewards";

defineProps<{ entry: BoardStewardState; target: string; session: { id: string; name: string } | null; chat: Chat | null; busy: boolean; failure: string; now: number }>();
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ choose: [name: string]; tell: [] }>();
</script>

<template>
  <div class="steward-talk" data-test="steward-talk">
    <p v-if="entry.kind === 'task' && entry.keepers.length > 1" class="steward-talk__to" data-test="steward-talk-to">
      Avec <button v-for="k in entry.keepers" :key="k.name" type="button" :aria-pressed="k.name === target" @click="$emit('choose', k.name)">{{ k.name }}</button>
    </p>
    <p v-else-if="session" class="steward-talk__to" data-test="steward-talk-to">Avec <b>{{ session.name }}</b></p>
    <SessionChat v-if="session && chat" :chat="chat" :session="session.name" :now="now">
      <template #footer>
        <BaseComposer v-model="message" v-model:files="files" surface="steward" :busy="busy" :failure="failure" label="Dire au steward" placeholder="Écrire au steward…" data-test="steward-talk-composer" @submit="$emit('tell')" />
      </template>
    </SessionChat>
    <div v-else class="steward-talk__start">
      <BaseEmpty>{{ session ? "La conversation se lit…" : "Personne à qui parler : il n'est pas encore né." }}</BaseEmpty>
      <BaseComposer v-if="session" v-model="message" v-model:files="files" surface="steward" :busy="busy" :failure="failure" label="Dire au steward" placeholder="Écrire au steward…" data-test="steward-talk-composer" @submit="$emit('tell')" />
    </div>
  </div>
</template>
