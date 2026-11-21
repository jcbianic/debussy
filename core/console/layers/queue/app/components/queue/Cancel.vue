<script setup lang="ts">
// Cancelling a job, in two steps: a button, then its confirmation, which can be given up (a running job has its whole process group stopped).
// Presenter: it emits the cancelling asked for; the page sends it and says what came of it.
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
