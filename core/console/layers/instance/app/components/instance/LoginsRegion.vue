<script setup lang="ts">
// The logins region of the Instance page (card 449): reads the logins through useInstanceLogins, once and after its acts, and draws them
// (`InstanceLogins`). A read that fails is said, with a way to read again; the page is not left without a word.
const { logins, error, refresh } = useInstanceLogins();
const { t } = useI18n();
</script>

<template>
  <InstanceLogins v-if="logins" :logins="logins" />
  <section v-else-if="error" class="instance-panel" :aria-label="t('instance.logins.label')" data-test="logins-error">
    <p class="instance-panel__hint" data-tone="bad">{{ t("instance.logins.error") }}</p>
    <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('instance.logins.retry')" data-test="logins-retry" @click="refresh()" />
  </section>
</template>
