<script setup lang="ts">
// Écrire à une session. Le message d'une session qui tourne est lu par son prochain run.
defineProps<{ live: boolean; busy: boolean; failure: string }>();
const text = defineModel<string>({ required: true });
defineEmits<{ submit: [] }>();
</script>

<template>
  <form class="form-stack form-stack--start" @submit.prevent="$emit('submit')">
    <UTextarea v-model="text" class="field-wide" :rows="3" :placeholder="live ? 'Le message sera lu par le prochain run…' : 'Écrire à la session…'" data-test="message" />
    <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
    <UButton type="submit" label="Envoyer" icon="i-lucide-send" :loading="busy" :disabled="!text.trim()" />
  </form>
</template>
