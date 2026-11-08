<script setup lang="ts">
// Le titre d'une session (ce à quoi elle sert, en quelques mots) et de quoi le changer sur place. L'état d'édition est celui du seul
// formulaire ; l'enregistrement est un événement, c'est la page qui l'envoie.
const props = defineProps<{ title: string; busy: boolean; failure: string }>();
const emit = defineEmits<{ save: [title: string] }>();

const editing = ref(false);
const draft = ref("");
const edit = () => { draft.value = props.title; editing.value = true; };
const save = () => { emit("save", draft.value.trim()); editing.value = false; };
</script>

<template>
  <div class="sess-title" data-test="title">
    <form v-if="editing" class="sess-title__form" @submit.prevent="save">
      <UInput v-model="draft" class="sess-title__input" maxlength="120" placeholder="Ce à quoi sert la session" aria-label="Titre" autofocus data-test="title-input" />
      <UButton type="submit" size="sm" label="Enregistrer" :loading="busy" data-test="title-save" />
      <UButton type="button" size="sm" color="neutral" variant="ghost" label="Annuler" @click="editing = false" />
    </form>
    <template v-else>
      <span class="sess-title__text" :data-empty="!title || undefined" data-test="title-text">{{ title || "sans titre" }}</span>
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-pencil" label="Modifier" data-test="title-edit" @click="edit" />
    </template>
    <span v-if="failure" class="sess-title__failure">{{ failure }}</span>
  </div>
</template>
