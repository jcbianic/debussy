<script setup lang="ts">
// What a prototype proposes to write, put to the Director before anything is written: the text, and two ways out. It draws; the page sends.
defineProps<{ text: string; busy?: boolean }>();
const emit = defineEmits<{ send: []; ignore: [] }>();
</script>

<template>
  <div class="card-proposal" data-test="card-prototype-proposal">
    <BaseNotice tone="info" icon="i-lucide-message-square-quote">{{ text }}</BaseNotice>
    <div class="card-proposal__acts">
      <UButton size="xs" label="Envoyer" icon="i-lucide-send" :loading="busy" data-test="card-prototype-send" @click="emit('send')" />
      <UButton size="xs" color="neutral" variant="ghost" label="Ignorer" data-test="card-prototype-ignore" @click="emit('ignore')" />
    </div>
  </div>
</template>
