<script setup lang="ts">
// The review's queue (the diff's, or the lines of a file of text: anything with a path, a line, perhaps an end_line, and a text), « En attente (n) »: each comment with its file and line, taken back (`discard`) or reworded (`amend`), and the
// button that sends them all as one batch (`send`). What the gateway refused is said under it, the queue kept. Nothing is sent by itself.

defineProps<{ queue: readonly { path: string; line: number; end_line?: number | null; text: string; files?: File[] }[]; sending?: boolean; failure?: string }>();
const emit = defineEmits<{ send: []; discard: [index: number]; amend: [index: number, text: string, files: File[]] }>();
const editing = ref<number | null>(null);
const draft = ref("");
const attached = ref<File[]>([]);   // the files of the comment being reworded
function edit(i: number, text: string, files: File[] = []) { editing.value = i; draft.value = text; attached.value = files; }
function save(i: number) {
  const text = draft.value.trim();
  if (text) emit("amend", i, text, attached.value);
  editing.value = null;
}
</script>

<template>
  <section class="card-review-queue" aria-label="Commentaires en attente" data-test="card-queue">
    <h3 data-test="card-queue-title">En attente ({{ queue.length }})</h3>
    <p v-if="!queue.length" class="card-review-queue__none">Aucun commentaire en file. Rien n'est envoyé tant que vous ne cliquez pas sur « Envoyer le lot ».</p>
    <ul v-else role="list">
      <li v-for="(c, i) in queue" :key="i" data-test="card-queued">
        <code class="mono">{{ c.path }}:{{ cardSpanText(c, "-") }}</code>
        <template v-if="editing === i">
          <BaseComposer v-model="draft" v-model:files="attached" surface="review-line" mode="form" aria-label="Modifier le commentaire" @keydown.esc="editing = null" @submit="save(i)" />
          <span class="card-review-queue__acts"><button type="button" data-test="card-queued-save" @click="save(i)">Enregistrer</button><button type="button" @click="editing = null">Annuler</button></span>
        </template>
        <template v-else>
          <span>{{ c.text }}<small v-if="c.files?.length" data-test="card-queued-files"> · {{ c.files.map((f) => f.name).join(", ") }}</small></span>
          <span class="card-review-queue__acts">
            <button type="button" data-test="card-queued-edit" @click="edit(i, c.text, c.files)">Modifier</button>
            <button type="button" aria-label="Retirer ce commentaire" data-test="card-queued-discard" @click="emit('discard', i)">Retirer</button>
          </span>
        </template>
      </li>
    </ul>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <button type="button" class="card-composer__go" :disabled="!queue.length || sending" data-test="card-queue-send" @click="emit('send')">{{ sending ? "Envoi…" : "Envoyer le lot" }}</button>
  </section>
</template>
