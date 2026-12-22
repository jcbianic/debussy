<script setup lang="ts">
// the account is read from Claude Code (a process), on its page only
const { t } = useI18n();
defineProps<{ current: boolean; collapsed: boolean }>();
</script>

<template>
  <NuxtLink :to="ACCOUNT_PAGE.to" class="rail__link" :aria-current="current ? 'page' : undefined" :aria-label="t('account.page')" data-test="account-link">
    <UIcon :name="ACCOUNT_PAGE.icon" class="icon-l" />
    <span v-if="!collapsed" class="rail__text"><b>{{ t("account.title") }}</b></span>
  </NuxtLink>
</template>
