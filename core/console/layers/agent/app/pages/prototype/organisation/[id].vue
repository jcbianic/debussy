<script setup lang="ts">
// PROTOTYPE, throwaway: an agent's page. Who it is (its persona, its instructions, its permissions), what it did (its assignments), and in
// the rail its figures, its place in the organisation, its versions, its alternatives, its file. « Apprendre de ses affectations » opens
// the ask (a stub). Made-up data (utils/prototypeOrg.ts).
definePageMeta({ crumbs: [{ label: "Organisation", to: "/prototype/organisation" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const agent = computed(() => agentProto(id.value));
const assignments = computed(() => agentProtoAssignments(id.value));
const boss = computed(() => (agent.value?.reportsTo ? agentProto(agent.value.reportsTo) ?? null : null));
const team = computed(() => agentProtoReports(id.value));
const alternatives = computed(() => (agent.value?.alternatives ?? []).map((x) => agentProto(x)!).filter(Boolean));
const learning = ref(false);
watch(id, () => (learning.value = false));
useCrumbName(id, computed(() => agent.value?.name));
useHead({ title: computed(() => `${agent.value?.name ?? id.value} · Organisation (prototype)`) });
</script>

<template>
  <AppPage v-if="agent" rail-label="Agent">
    <template #title><span class="proto-title"><AgentProtoFace :agent="agent" size="m" />{{ agent.name }}</span></template>
    <template #meta>
      <BaseMeta>
        <span class="proto-dept" :data-tint="agentProtoDepartment(agent.department).tint">{{ agentProtoDepartment(agent.department).label }}</span>
        <span>{{ agent.functions.join(" · ") }}</span>
        <span>rend compte à {{ boss?.name ?? "le Directeur" }}</span>
        <span class="num">{{ agent.model }} · {{ agent.effort }}</span>
        <span class="num">version {{ agent.version }}</span>
      </BaseMeta>
    </template>
    <template #actions>
      <UButton icon="i-lucide-graduation-cap" label="Apprendre de ses affectations" :disabled="learning" @click="learning = true" />
      <UButton icon="i-lucide-file-pen" color="neutral" variant="outline" :label="agent.file" disabled />
    </template>
    <AgentProtoLearn v-if="learning" :agent="agent" :total="assignments.length" @close="learning = false" />
    <AgentProtoProfile :agent="agent" />
    <AgentProtoAssignments :assignments="assignments" :current="agent.version" />
    <template #rail>
      <AgentProtoRail :agent="agent" :boss="boss" :team="team" :alternatives="alternatives" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice tone="bad" icon="i-lucide-user-x">Pas d'agent {{ id }}.</BaseNotice>
  </AppPage>
</template>
