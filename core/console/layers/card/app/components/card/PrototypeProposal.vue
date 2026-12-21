<script setup lang="ts">
const { t } = useI18n();
defineProps<{ text: string; busy?: boolean }>();
const emit = defineEmits<{ send: []; ignore: [] }>();
</script>

<template>
  <div class="card-proposal" data-test="card-prototype-proposal">
    <BaseNotice tone="info" icon="i-lucide-message-square-quote">{{ text }}</BaseNotice>
    <div class="card-proposal__acts">
      <UButton size="xs" :label="t('card.proposal.send')" icon="i-lucide-send" :loading="busy" data-test="card-prototype-send" @click="emit('send')" />
      <UButton size="xs" color="neutral" variant="ghost" :label="t('card.proposal.ignore')" data-test="card-prototype-ignore" @click="emit('ignore')" />
    </div>
  </div>
</template>
