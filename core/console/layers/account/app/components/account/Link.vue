<script setup lang="ts">
// The account, at the foot of the sidebar beside the appearance: a quiet link to its page, not an entry of the navigation (it is seldom
// visited). It reads nothing: the account is read from Claude Code (a process), on its page only. With the sidebar folded, an icon.
const { t } = useI18n();
defineProps<{ current: boolean; collapsed: boolean }>();
</script>

<template>
  <NuxtLink :to="ACCOUNT_PAGE.to" class="rail__link" :aria-current="current ? 'page' : undefined" :aria-label="t('account.page')" data-test="account-link">
    <UIcon :name="ACCOUNT_PAGE.icon" class="icon-l" />
    <span v-if="!collapsed" class="rail__text"><b>{{ t("account.title") }}</b></span>
  </NuxtLink>
</template>
