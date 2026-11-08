<script setup lang="ts">
// La définition du board, à éditer : le texte TOML de son fichier, que la passerelle vérifie tout entier à l'enregistrement. Une erreur
// est refusée avec sa place (« states[2].from : … ») et ne change rien : le board reste sur sa définition active. Présentateur : la page
// tient le brouillon (v-model) et l'enregistre.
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
[[states]]                    id (un mot), label, start = true, from = ["…"], when = { … }
[[columns]]                   id, label, states = ["…"]   (sans : une colonne par état)
[[artifacts]]                 id, label                   (les types d'artefact des cartes)
[master]                      model, instructions         (la session qui veille sur le board)

when = { artifact = "diff" }               un artefact de ce type est sur la carte
when = { verdict = "go", by = "director" } ce verdict a été posé (by : facultatif)
when = { children = "done" }               toutes les cartes enfants sont à cet état
when = { event = "note" }                  le journal de la carte a une ligne de ce genre
when = { all = [ … ] }, { any = [ … ] }, [ … ] (une liste : toutes)</pre>
    </details>
  </section>
</template>
