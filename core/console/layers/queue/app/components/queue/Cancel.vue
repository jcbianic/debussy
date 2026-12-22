<script setup lang="ts">
const { t } = useI18n();
defineProps<{ busy: boolean }>();
const emit = defineEmits<{ cancel: [] }>();
const confirming = ref(false);
</script>

<template>
  <span class="queue-cancel">
    <UButton v-if="!confirming" size="xs" color="neutral" variant="outline" icon="i-lucide-x" :label="t('queue.cancel')" data-test="queue-cancel" @click.stop="confirming = true" />
    <template v-else>
      <UButton size="xs" color="neutral" icon="i-lucide-x" :label="t('queue.cancelConfirm')" :loading="busy" data-test="queue-cancel-confirm" @click.stop="emit('cancel'); confirming = false" />
      <UButton size="xs" color="neutral" variant="ghost" :label="t('queue.keep')" data-test="queue-cancel-keep" @click.stop="confirming = false" />
    </template>
  </span>
</template>
