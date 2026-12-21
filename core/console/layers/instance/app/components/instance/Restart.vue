<script setup lang="ts">
defineProps<{ busy: boolean; restarting: boolean }>();
const emit = defineEmits<{ restart: [] }>();
const { t } = useI18n();
const confirming = ref(false);
function confirm() { confirming.value = false; emit("restart"); }
</script>

<template>
  <div class="instance-restart">
    <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-rotate-cw" :label="t('instance.restart.button')"
             :loading="busy || restarting" :disabled="restarting" data-test="instance-restart" @click="confirming = true" />
    <template v-else>
      <UButton size="sm" icon="i-lucide-rotate-cw" :label="t('instance.acts.restartConfirm')" data-test="instance-restart-confirm" @click="confirm" />
      <UButton size="sm" color="neutral" variant="ghost" :label="t('instance.cancel')" @click="confirming = false" />
    </template>
  </div>
</template>
