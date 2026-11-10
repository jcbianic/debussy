<script setup lang="ts">
// The conversations with a board's master, in a panel that opens from its pill in the board's page header: the conversations side by
// side (a new one to begin, the archived ones when asked, the one shown archived from here), what was said and done in it, run by run,
// drawn by the Session layer's components (a session is shown only through them), what to tell it below (the first message makes it
// born, told the board's instructions), and its session page one click away. Presenter: the page reads the conversation
// (useBoardMaster).
import type { BoardConversation, BoardMaster, BoardView } from "../../utils/boards";

// A board whose definition no longer reads asks its master to help repair it (`board.problem`).
const props = defineProps<{
  board: BoardView; master: BoardMaster | null; conversations: BoardConversation[]; selected: string; fresh: boolean;
  chat: Chat | null; now: number; busy: boolean; failure: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
const emit = defineEmits<{ tell: []; pick: [name: string]; begin: []; archive: [name: string] }>();
// The conversations drawn: those not archived, and the archived ones when asked; « Nouvelle » is the choice of "".
const options = computed(() => [
  ...props.conversations.filter((c) => archived.value || !c.archived).map((c) => ({ id: c.name, label: c.archived ? `${c.name} (archivée)` : c.name })),
  { id: "", label: "+ Nouvelle conversation" },
]);
const choose = (name: string) => (name ? emit("pick", name) : emit("begin"));
const shown = computed(() => props.conversations.find((c) => c.name === props.selected));
</script>

<template>
  <USlideover v-model:open="open" :title="`Master · ${board.name}`" :description="master ? master.name : 'pas encore démarré'"
              :ui="{ content: 'board-talk', body: 'board-talk__body' }">
    <template #actions>
      <UButton v-if="master" :to="sessionPath(master)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" label="Sa page" data-test="board-master-page" />
    </template>
    <template #body>
      <div class="board-talk__bar" data-test="board-talks">
        <BaseSegmented :model-value="fresh ? '' : selected" :options="options" label="Conversations avec le master" data-test="board-talk-pick" @update:model-value="choose" />
        <label class="board-talk__archived"><input v-model="archived" type="checkbox" data-test="board-talk-archived" > Archivées</label>
        <UButton v-if="shown && !shown.archived && !fresh" size="sm" color="neutral" variant="ghost" icon="i-lucide-archive" label="Archiver" data-test="board-talk-archive" @click="$emit('archive', shown.name)" />
      </div>
      <SessionChat v-if="master && chat" :chat="chat" :session="master.name" :now="now">
        <template #footer>
          <BaseComposer v-model="message" v-model:files="files" :busy="busy" :failure="failure" :rows="3" label="Dire au master"
                        :placeholder="board.problem ? 'Aide-moi à réparer sa définition.' : 'Où en est le board ?'" data-test="board-talk" @submit="$emit('tell')" />
        </template>
      </SessionChat>
      <div v-else class="board-talk__start" data-test="board-talk-start">
        <BaseEmpty v-if="master">La conversation se lit…</BaseEmpty>
        <BaseEmpty v-else-if="fresh">Nouvelle conversation : le premier message la fait naître, avec les instructions du board.</BaseEmpty>
        <BaseEmpty v-else>Pas encore de master : le premier message le fait naître, une affectation du board, avec les instructions du board.</BaseEmpty>
        <BaseComposer v-model="message" v-model:files="files" :busy="busy" :failure="failure" :rows="3" label="Dire au master"
                      :placeholder="board.problem ? 'Aide-moi à réparer sa définition.' : 'Où en est le board ?'" data-test="board-talk" @submit="$emit('tell')" />
      </div>
    </template>
  </USlideover>
</template>
