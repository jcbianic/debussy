<script setup lang="ts">
// PROTOTYPE: an agent's assignments, newest first: whom it worked for and as what, the version of the agent it was, how long, what it cost
// (its sessions and all they delegated), how it ended, how many times the Director had to step in. A filter on how they stand.
import type { ProtoAssignment } from "../../../utils/prototypeOrg";

const props = defineProps<{ assignments: ProtoAssignment[]; current: string }>();
type Show = "all" | "live" | "done" | "failed";
const show = ref<Show>("all");
const OPTIONS = computed(() => [
  { id: "all" as const, label: `Toutes · ${props.assignments.length}` },
  { id: "live" as const, label: `En cours · ${props.assignments.filter((a) => a.outcome === "running" || a.outcome === "awaits").length}` },
  { id: "done" as const, label: "Terminées" },
  { id: "failed" as const, label: "Échouées" },
]);
const rows = computed(() => props.assignments.filter((a) => show.value === "all"
  || (show.value === "live" ? ["running", "awaits"].includes(a.outcome) : show.value === "failed" ? ["failure", "abandoned"].includes(a.outcome) : ["success", "failure", "abandoned"].includes(a.outcome))));
// The function only when the agent holds more than one: an orchestrator's are all the same.
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "owner", label: "Pour" }, ...(new Set(props.assignments.map((a) => a.fn)).size > 1 ? [{ id: "fn", label: "Fonction" }] : []), { id: "version", label: "Version" },
  { id: "born", label: "Née" }, { id: "hours", label: "Durée", class: "num" }, { id: "cost", label: "Coût", class: "num" }, { id: "interventions", label: "Directeur", class: "num" },
  { id: "outcome", label: "Issue" },
]);
const date = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
</script>

<template>
  <section class="proto-section">
    <h2 class="proto-section__title"><UIcon name="i-lucide-history" class="icon-s" />Affectations<span class="proto-section__hint">de la plus récente à la plus ancienne</span></h2>
    <BaseToolbar><BaseSegmented v-model="show" :options="OPTIONS" label="Quelles affectations" /></BaseToolbar>
    <BaseTable :rows="rows" :columns="COLUMNS" :row-key="(a) => a.id">
      <template #cell-owner="{ row }">
        <span class="proto-owner">{{ row.ownerLabel }}</span>
        <span class="proto-owner__key">affectation:{{ row.id }} · {{ row.owner }} · <template v-if="row.relief">passée à {{ row.relief }} % du contexte</template><template v-else>{{ row.sessions }} session(s)</template></span>
        <span v-if="row.lesson" class="proto-lesson"><UIcon name="i-lucide-lightbulb" class="icon-s" />{{ row.lesson }}</span>
      </template>
      <template #cell-version="{ row }"><span class="proto-version" :data-current="row.version === current || undefined">{{ row.version }}</span></template>
      <template #cell-born="{ row }"><span class="num">{{ date(row.born) }}</span></template>
      <template #cell-hours="{ row }">{{ agentProtoHours(row.hours) }}</template>
      <template #cell-cost="{ row }">{{ usd(row.cost) }}</template>
      <template #cell-interventions="{ row }">{{ row.interventions || "—" }}</template>
      <template #cell-outcome="{ row }"><BasePill :tone="AGENT_PROTO_OUTCOMES[row.outcome].tone">{{ AGENT_PROTO_OUTCOMES[row.outcome].label }}</BasePill></template>
    </BaseTable>
  </section>
</template>
