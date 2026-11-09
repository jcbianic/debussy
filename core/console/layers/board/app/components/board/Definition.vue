<script setup lang="ts">
// The board's definition, to edit: the TOML text of its file, which the gateway checks whole when it is saved. A mistake is refused with
// its place (« states[2].from : … ») and changes nothing: the board stays on its active definition. Presenter: the page holds the draft
// (v-model) and saves it.
import type { BoardFile } from "../../utils/boards";

defineProps<{ file: BoardFile; busy: boolean; failure: string; dirty: boolean }>();
const draft = defineModel<string>({ required: true });
defineEmits<{ save: []; reset: [] }>();
</script>

<template>
  <section class="board-definition" data-test="board-definition">
    <p class="board-definition__file"><code>{{ file.path }}</code> — {{ boardFileText(file) }}</p>
    <BaseNotice v-if="file.problem" tone="bad" icon="i-lucide-file-warning" data-test="board-file-problem">{{ file.problem }}</BaseNotice>
    <form class="form-stack form-stack--start" @submit.prevent="$emit('save')">
      <UTextarea v-model="draft" class="field-wide board-editor" :rows="24" spellcheck="false" aria-label="Définition du board (TOML)" data-test="board-editor" />
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-save-error">{{ failure }}</BaseNotice>
      <div class="board-definition__actions">
        <UButton type="submit" label="Enregistrer" icon="i-lucide-save" :loading="busy" :disabled="!dirty" data-test="board-save" />
        <UButton color="neutral" variant="ghost" label="Revenir au fichier" :disabled="!dirty" @click="$emit('reset')" />
      </div>
    </form>
    <details class="board-grammar">
      <summary>La grammaire d'un board</summary>
      <pre>[board]                       name (requis), description
[[states]]                    id (un mot), label, from = ["…"]   (sans from : de partout)
                              outcome = "success" | "failure"   (une carte y finit)
[[types]]                     id (un mot), label, description, states = ["…"]   (son chemin)
                              from = { état = ["…"] }   (remplace celui du board)
[[columns]]                   id, label, states = ["…"]   (sans : une colonne par état)
[[artifacts]]                 id, label                   (les types d'artefact des cartes)
[master]                      model, instructions         (la session qui veille sur le board)

Une carte naît au premier état du chemin de son type (le premier type, si elle n'en nomme
pas), et ne passe que par lui. Hors de son chemin, elle peut toujours revenir à sa naissance.
Pas encore de condition d'entrée (when) : une carte n'a ni artefact, ni verdict, ni enfant.</pre>
    </details>
  </section>
</template>
