<script setup lang="ts">
// the account is read from Claude Code (a process), on its page only
const { t } = useI18n();
defineProps<{ current: boolean; collapsed: boolean }>();
</script>

<template>
  <UTooltip :text="t('account.title')" :content="{ side: 'right' }" :delay-duration="0" :disabled="!collapsed">
  <NuxtLink :to="ACCOUNT_PAGE.to" class="rail__link" :aria-current="current ? 'page' : undefined" :aria-label="collapsed ? t('account.title') : undefined" data-test="account-link">
    <UIcon :name="ACCOUNT_PAGE.icon" class="icon-l" />
    <span v-if="!collapsed" class="rail__text"><b>{{ t("account.title") }}</b></span>
  </NuxtLink>
  </UTooltip>
</template>
