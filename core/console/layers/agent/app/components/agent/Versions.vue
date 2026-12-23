<script setup lang="ts">
// a number the agent never had opens nothing; the row lights up under the pointer so that it reads as openable
import type { AgentAssignments, AgentVersion } from "../../utils/assignments";
import type { Owners } from "../../../../../app/utils/owner";

const props = defineProps<{
  versions: AgentVersion[];
  open?: number | null;
  missions?: AgentAssignments | null;
  error?: boolean;
  owners?: Owners;
  at: { page: number; size: number };
  now: number;
}>();
defineEmits<{ open: [number: number]; close: []; page: [page: number]; size: [size: number] }>();
const { t } = useI18n();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "number", label: t("agent.col.number") }, { id: "since", label: t("agent.col.since"), class: "agent-version__since" }, { id: "assignments", label: t("agent.col.assignments"), class: "num", align: "end" },
  { id: "cost", label: t("agent.col.cost"), class: "num", align: "end" }, { id: "open", label: "", class: "agent-version__open", align: "end" },
]);
const rowAttrs = () => ({ "data-test": "agent-version" });
const { shortTime, usd } = useFormat();
const opened = computed(() => props.versions.find((v) => v.number === props.open));
const before = computed(() => props.versions.find((v) => v.number === (props.open ?? 0) - 1));
const folded = ref(false);
const bounds = computed(() => pageBounds(props.missions?.total ?? 0, props.at.page, props.at.size));
</script>

<template>
  <section v-if="opened" class="agent-version" data-test="version-detail">
    <button type="button" class="agent-version__back" data-test="version-back" @click="$emit('close')"><UIcon name="i-lucide-arrow-left" class="icon-s" /> {{ $t('agent.version.back') }}</button>
    <header class="agent-version__head">
      <h3 class="agent-version__id"><span class="agent-version__n">{{ `v${opened.number}` }}</span><BasePill v-if="opened.declared" tone="active" outline>{{ $t('agent.table.declared') }}</BasePill></h3>
      <BaseMeta class="agent-version__meta">
        <span :title="$t('agent.version.fingerprint')"><UIcon name="i-lucide-fingerprint" class="icon-s" /><span class="mono">{{ opened.fingerprint }}</span></span>
        <span :title="$t('agent.version.born', { when: shortTime(opened.since) })"><UIcon name="i-lucide-calendar" class="icon-s" />{{ shortTime(opened.since) }}</span>
        <span :title="$t('agent.version.missions', { n: opened.assignments })"><UIcon name="i-lucide-list-checks" class="icon-s" /><b class="num">{{ opened.assignments }}</b></span>
        <span :title="$t('agent.col.cost')"><UIcon name="i-lucide-coins" class="icon-s" /><b class="num">{{ usd(opened.cost_usd) }}</b></span>
      </BaseMeta>
    </header>
    <AgentVersionContent :version="opened" :before="before" />
    <BaseFold v-model:open="folded" name="version-missions" :title="$t('agent.version.missionsTitle')" icon="i-lucide-list-checks" :count="opened.assignments">
      <template v-if="missions">
        <AgentTable :assignments="missions.assignments" :owners="owners" :now="now" one-version />
        <BasePager :page="bounds.page" :pages="bounds.pages" :from="bounds.from" :to="bounds.to" :total="missions.total" :size="at.size" :sizes="PAGE_SIZES"
                   @page="$emit('page', $event)" @size="$emit('size', $event)" />
      </template>
      <BaseNotice v-else-if="error" tone="bad" icon="i-lucide-unplug" data-test="missions-unreadable">{{ $t('agent.missions.unreadable') }}</BaseNotice>
      <AgentSkeleton v-else data-test="missions-skeleton" />
    </BaseFold>
  </section>
  <BaseTable v-else :rows="versions" :columns="COLUMNS" :row-key="(v) => v.number" :row-attrs="rowAttrs" selectable class="agent-versions" data-test="agent-versions" @select="$emit('open', $event.number)">
    <template #cell-number="{ row }">
      <span class="agent-version__id"><span class="agent-name">{{ `v${row.number}` }}</span><BasePill v-if="row.declared" tone="active" outline>{{ $t('agent.table.declared') }}</BasePill></span>
      <span class="agent-title mono">{{ row.fingerprint }}</span>
    </template>
    <template #cell-since="{ row }">{{ shortTime(row.since) }}</template>
    <template #cell-assignments="{ row }">{{ row.assignments }}</template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
    <template #cell-open="{ row }">
      <button type="button" class="agent-version__go" :aria-label="$t('agent.version.open', { n: row.number })" data-test="version-open"><UIcon name="i-lucide-chevron-right" class="icon-s" /></button>
    </template>
  </BaseTable>
</template>
