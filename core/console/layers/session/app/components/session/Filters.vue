<script setup lang="ts">
// Search, filter by status, show the archived ones too. The state is the caller's (see useSessionTable): the server filters.
import type { StatusFilter } from "../../utils/sessions";

const query = defineModel<string>("query", { required: true });
const status = defineModel<StatusFilter>("status", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
const { t } = useI18n();
const FILTERS = computed<{ id: StatusFilter; label: string }[]>(() => [{ id: "all", label: t("session.filters.all") }, { id: "ongoing", label: t("session.filters.ongoing") }, { id: "ended", label: t("session.filters.ended") }]);
</script>

<template>
  <BaseToolbar>
    <BaseSearch v-model="query" :label="$t('session.filters.search')" :placeholder="$t('session.filters.placeholder')" data-test="search" />
    <BaseSegmented v-model="status" :options="FILTERS" :label="$t('session.filters.status')" />
    <BaseCheck v-model="archived" data-test="show-archived">{{ $t('session.filters.archived') }}</BaseCheck>
  </BaseToolbar>
</template>
