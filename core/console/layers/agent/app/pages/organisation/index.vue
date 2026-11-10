<script setup lang="ts">
// Orchestrator: the Organisation page, the roles the core and the instance declare (ADR 0032), each with the assignments that hold it and what
// they cost. Read once: the gateway reads files for it. It alone speaks to the brick's composables; the agent/ components only show.
definePageMeta({ crumbs: [{ label: "Organisation" }] });
useHead({ title: "Organisation" });

const { ready, data, roles, error } = useAgentRoles();
await ready;
</script>

<template>
  <AppPage>
    <template #title>Organisation</template>
    <template #meta><BaseMeta class="meta--fixed"><span>Les rôles que le core et l'instance déclarent, et les assignments qui les tiennent.</span></BaseMeta></template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!roles.length">Aucun rôle déclaré.</BaseEmpty>
      <AgentRoster v-else :roles="roles" />
    </template>
  </AppPage>
</template>
