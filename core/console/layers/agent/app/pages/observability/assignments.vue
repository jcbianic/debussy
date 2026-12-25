<script setup lang="ts">
definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("agent.assignments") }], observability: { label: tk("agent.assignments"), order: 30 }, reads: ({ query }) => [agentReads().assignments(pageParams(query))] });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("agent.assignments"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();
const owners = useOwners();

const { ready, data, assignments, total, bounds, at, show, resize, error } = useAssignmentList();
await ready;
const now = useNow();
</script>

<template>
  <AppPage>
    <template #title>{{ $t('shell.observability.label') }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ $t('agent.page.assignmentsMeta') }}</span></BaseMeta></template>

    <BaseTabs :tabs="tabs" :label="$t('shell.observability.label')" :counts="counts" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ $t('agent.page.gateway') }}</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!total">{{ $t('agent.page.noAssignment') }}</BaseEmpty>
      <template v-else>
        <AgentTable :assignments="assignments" :owners="owners" :now="now" />
        <BasePager :page="bounds.page" :pages="bounds.pages" :from="bounds.from" :to="bounds.to" :total="total" :size="at.size" :sizes="PAGE_SIZES"
                   @page="show" @size="resize" />
      </template>
    </template>
  </AppPage>
</template>
