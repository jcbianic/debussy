<script setup lang="ts">
// Write to a session. The message to a session that runs is read by its next run.
defineProps<{ live: boolean; busy: boolean; failure: string }>();
const text = defineModel<string>({ required: true });
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseComposer v-model="text" :busy="busy" :failure="failure" :placeholder="live ? 'Le message sera lu par le prochain run…' : 'Écrire à la session…'" data-test="message" @submit="$emit('submit')" />
</template>
