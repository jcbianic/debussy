<script setup lang="ts">
// The form of a new board: its id (the only one required: it names its file, boards/<id>.toml), its name, what it must do, in words,
// and, folded, its repository (the instance's Product by default) and the path of its clone (Debussy's by default). Its Board Steward is
// born and writes its file in the instance's repository from there. Presenter: the page holds the form (v-model:form) and sends
// it (useBoardCreation). `idMax`: the most an id holds, the gateway's (GET /limits); unknown, the gateway alone holds it.
import type { NewBoard } from "../../utils/boards";

const props = defineProps<{ busy: boolean; error: string; ready: boolean; idMax?: number }>();
const idHelp = computed(() => `le nom de son fichier : minuscules, chiffres, . _ -${props.idMax ? ` (${props.idMax} au plus)` : ""} ; fixé à la création`);
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoard>("form", { required: true });
function set(field: keyof NewBoard, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouveau board" trigger="Nouveau board" submit="Demander" :busy="busy" :error="error" :ready="ready" data-test="new-board" @submit="$emit('submit')">
    <UFormField label="Id" required :help="idHelp"><UInput :model-value="form.id" class="field-wide" :maxlength="idMax" autofocus data-test="new-board-id" @update:model-value="(v) => set('id', v)" /></UFormField>
    <UFormField label="Nom" help="ce que la console montre (par défaut : l'id)"><UInput :model-value="form.name" class="field-wide" data-test="new-board-name" @update:model-value="(v) => set('name', v)" /></UFormField>
    <UFormField label="Ce qu'il doit faire" help="ses états, ce qu'il faut pour entrer dans chacun… ; son Steward naît et écrit son fichier dans le dépôt de l'instance"><UTextarea :model-value="form.brief" class="field-wide" :rows="6" data-test="new-board-brief" @update:model-value="(v) => set('brief', v)" /></UFormField>
    <details class="form-more">
      <summary>Dépôt et clone</summary>
      <div class="form-stack">
        <UFormField label="Dépôt" help="owner/name : le dépôt que ses cartes font avancer"><UInput :model-value="form.repository" class="field-wide" placeholder="le Product de l'instance" data-test="new-board-repository" @update:model-value="(v) => set('repository', v)" /></UFormField>
        <UFormField label="Clone" help="un chemin absolu de cette machine, où son dépôt est cloné"><UInput :model-value="form.clone" class="field-wide" placeholder="celui de Debussy, dans le runtime de l'instance" data-test="new-board-clone" @update:model-value="(v) => set('clone', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
