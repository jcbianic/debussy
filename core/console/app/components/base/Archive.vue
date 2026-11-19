<script setup lang="ts">
// Archiving, in two steps: a button, then its confirmation, which can be cancelled. When `askReason` is given (the placeholder of its
// field), the confirmation also asks why, and cancelling forgets what was typed. Presenter: it emits the archiving asked for, with the
// reason typed (empty: none); the caller sends it and says what it did.
defineProps<{ busy: boolean; askReason?: string }>();
const emit = defineEmits<{ archive: [reason: string] }>();
const confirming = ref(false);
const reason = ref("");
function cancel() { confirming.value = false; reason.value = ""; }
</script>

<template>
  <div class="archive">
    <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-archive" :label="$t('shell.archive.archive')" data-test="archive" @click="confirming = true" />
    <template v-else>
      <UInput v-if="askReason" v-model="reason" size="sm" class="archive__reason" :placeholder="askReason" :aria-label="$t('shell.archive.reason')" data-test="archive-reason" />
      <UButton size="sm" color="neutral" icon="i-lucide-archive" :label="$t('shell.archive.confirm')" :loading="busy" data-test="archive-confirm" @click="emit('archive', reason)" />
      <UButton size="sm" color="neutral" variant="ghost" :label="$t('shell.archive.cancel')" data-test="archive-cancel" @click="cancel" />
    </template>
  </div>
</template>
