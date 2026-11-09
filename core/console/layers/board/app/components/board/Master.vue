<script setup lang="ts">
// The conversation with a board's master, in a panel that opens from its card in the header: what was said and done, run by run, drawn
// by the Session layer's components (a session is shown only through them), what to tell it below (the first message makes it born,
// told the board's instructions), and its session page one click away. Presenter: the layout reads the conversation (useBoardTalk).
import type { BoardMasters, BoardView } from "../../utils/boards";

// A board whose definition no longer reads asks its master to help repair it (`board.problem`).
defineProps<{ board: BoardView | null; master: BoardMasters[string] | null; chat: Chat | null; now: number; busy: boolean; failure: string }>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
defineEmits<{ tell: [] }>();
</script>

<template>
  <USlideover v-model:open="open" :title="board ? `Master · ${board.name}` : 'Master du board'" :description="master ? master.name : 'pas encore démarré'"
              :ui="{ content: 'board-talk', body: 'board-talk__body' }">
    <template #actions>
      <UButton v-if="master" :to="sessionPath(master)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" label="Sa page" data-test="board-master-page" />
    </template>
    <template #body>
      <SessionChat v-if="master && chat" :chat="chat" :now="now">
        <template #footer>
          <BaseComposer v-model="message" :busy="busy" :failure="failure" :rows="3" label="Dire au master"
                        :placeholder="board?.problem ? 'Aide-moi à réparer sa définition.' : 'Où en est le board ?'" data-test="board-talk" @submit="$emit('tell')" />
        </template>
      </SessionChat>
      <div v-else class="board-talk__start" data-test="board-talk-start">
        <BaseEmpty v-if="master">La conversation se lit…</BaseEmpty>
        <BaseEmpty v-else>Pas encore de master : le premier message le fait naître, un agent du board, avec les instructions du board.</BaseEmpty>
        <BaseComposer v-model="message" :busy="busy" :failure="failure" :rows="3" label="Dire au master"
                      :placeholder="board?.problem ? 'Aide-moi à réparer sa définition.' : 'Où en est le board ?'" data-test="board-talk" @submit="$emit('tell')" />
      </div>
    </template>
  </USlideover>
</template>
