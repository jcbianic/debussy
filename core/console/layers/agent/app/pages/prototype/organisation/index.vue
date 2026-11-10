<script setup lang="ts">
// PROTOTYPE, throwaway (docs/research/agents-identites-et-organisation.md): the Organisation page, the agents as identities with their
// faces, by department, with whom they report to. Three variants on this route, `?variant=A|B|C`, flipped by the floating bar: A the
// classic chart, B the tree with its figures and a preview, C the rings. Made-up data (utils/prototypeOrg.ts), nothing read from the gateway.
definePageMeta({ crumbs: [{ label: "Organisation" }] });
useHead({ title: "Organisation (prototype)" });
const VARIANTS = [{ key: "A", label: "Organigramme" }, { key: "B", label: "Arbre et aperçu" }, { key: "C", label: "Constellation" }] as const;
const route = useRoute();
const variant = computed(() => VARIANTS.find((v) => v.key === route.query.variant)?.key ?? "A");
const pick = (key: string) => navigateTo({ query: { ...route.query, variant: key } }, { replace: true });
const totals = agentProtoTotals();
const recent = Object.fromEntries(PROTO_AGENTS.map((a) => [a.id, agentProtoAssignments(a.id).slice(0, 4)]));
</script>

<template>
  <AppPage>
    <template #title>Organisation</template>
    <template #meta>
      <BaseMeta class="num">
        <span>{{ totals.agents }} agents</span><span>{{ totals.departments }} départements</span>
        <span>{{ totals.active }} affectations en cours</span><span>{{ usd(totals.cost30) }} sur 30 jours</span>
      </BaseMeta>
    </template>
    <template #actions>
      <BasePill tone="warn">prototype · données fictives</BasePill>
      <UButton icon="i-lucide-user-plus" color="neutral" variant="outline" label="Nouvel agent" disabled />
    </template>
    <div class="proto-org">
      <AgentProtoOrgChart v-if="variant === 'A'" :agents="PROTO_AGENTS" />
      <AgentProtoOrgOutline v-else-if="variant === 'B'" :agents="PROTO_AGENTS" :recent="recent" />
      <AgentProtoOrgRadial v-else :agents="PROTO_AGENTS" @select="(id) => navigateTo(agentProtoPath(id))" />
    </div>
    <AppPrototypeSwitcher :variants="VARIANTS" :current="variant" @pick="pick" />
  </AppPage>
</template>
