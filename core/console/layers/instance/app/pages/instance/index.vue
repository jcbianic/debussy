<script setup lang="ts">
// Orchestrateur : l'instance qui tourne (son nom, sa version, celle de Debussy) et ses mises à jour, que le Directeur vérifie ici.
import { aboutFacts, displayName } from "../../utils/instance";

definePageMeta({ crumbs: [{ label: "Instance" }] });
const { ready, about, error, update, check, checking, failure } = useInstance();
await ready;
useHead({ title: () => `${displayName(about.value)} · Debussy` });
</script>

<template>
  <div class="page">
    <BasePageHeader>
      <template #title>{{ displayName(about) }}</template>
    </BasePageHeader>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="about">
      <BaseFacts :facts="aboutFacts(about)" data-test="about" />
      <InstanceUpdatePanel :update="update" :busy="checking" :error="failure" @check="check" />
    </template>
  </div>
</template>
