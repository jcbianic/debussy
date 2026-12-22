<script setup lang="ts">
import type { ReadState } from "../../composables/useSessionVerbatim";

defineProps<{ state: ReadState | undefined }>();
defineEmits<{ retry: [] }>();
</script>

<template>
  <div v-if="state === 'slow'" class="load" aria-live="polite" data-test="loading"><UIcon name="i-lucide-loader-circle" class="icon-s" />{{ $t('session.verbatim.loading') }}</div>
  <div v-else-if="state === 'down'" class="read-note" data-tone="bad" role="alert" data-test="read-down">
    <UIcon name="i-lucide-circle-alert" class="icon-s" /><span>{{ $t('session.verbatim.down') }}</span>
    <button type="button" class="read-note__act" data-test="retry" @click="$emit('retry')">{{ $t('session.verbatim.retry') }}</button>
  </div>
  <div v-else-if="state === 'gone'" class="read-note" data-tone="bad" role="alert" data-test="read-gone"><UIcon name="i-lucide-circle-alert" class="icon-s" /><span>{{ $t('session.verbatim.gone') }}</span></div>
</template>
