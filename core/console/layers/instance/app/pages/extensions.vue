<script setup lang="ts">
// Orchestrator: the Extensions page (ADR 0057). What the instance declares and how each loaded, read as it started; and a conversation
// with the agent that manages them (the instance steward: its pill, here and in the session the page opens), by extension or in general.
// Turning one on or off, installing, repairing: said to the agent, which edits debussy.toml; the console never does. A change applies at
// the restart: the page says so when the file differs from what runs, and offers it (confirmed).
definePageMeta({ crumbs: [{ label: tk("instance.extensions") }] });
const { t } = useI18n();
useHead({ title: () => t("instance.extensions") });
const e = useInstanceExtensions();
const upkept = useInstanceUpkeep();
const steward = useInstanceSteward();
const { about, ready: aboutReady } = useInstance();
const { upkeep, transition, restarting, restartFailure } = upkept;
await Promise.all([e.ready, upkept.ready, steward.ready, aboutReady]);
const now = useNow();
onMounted(() => { void e.refresh(); });
const restart = computed(() => instanceExtensionsRestart(upkeep.value));
</script>

<template>
  <AppPage rail-label="Extensions">
    <template #title>Extensions</template>
    <template #meta>
      <BaseMeta data-test="extensions-meta">
        <span>{{ instanceExtensionsSaid(e.extensions.value ?? []) }}</span><span class="mono">debussy.toml · [extensions.&lt;nom&gt;]</span>
        <InstanceAgentPill :persona="steward.persona.value" post="instance-steward" />
      </BaseMeta>
    </template>
    <BaseNotice v-if="!about?.instance" icon="i-lucide-info">Aucune instance : Debussy tourne nu (pas de <code>debussy.toml</code>).</BaseNotice>
    <div v-else class="instance-page">
      <p class="instance-extensions__intro">
        Ce qui est branché sur l'instance, tel qu'au démarrage. On les gère en parlant à l'agent : choisissez une extension, ou ouvrez une
        discussion libre. C'est lui qui édite <code>debussy.toml</code> pour vous ; la console ne l'écrit jamais.
      </p>
      <InstanceTransition v-if="transition" :transition="transition" :phase="upkeep?.phase ?? null" :now="now" @dismiss="upkept.dismiss" />
      <BaseNotice v-if="restartFailure" tone="bad" icon="i-lucide-circle-alert">{{ restartFailure }}</BaseNotice>
      <div v-if="restart && !transition" class="notice" data-tone="warn" role="status" data-test="extensions-restart-needed">
        <UIcon name="i-lucide-rotate-cw" class="icon-m" />
        <span class="instance-extensions__need"><b>Redémarrage requis</b> pour appliquer : {{ restart }}.</span>
        <InstanceRestart :busy="restarting" :restarting="instanceBusy(upkeep, 'restart')" @restart="upkept.restart" />
      </div>
      <InstanceExtensions v-model="e.draft.value" :extensions="e.extensions.value ?? []" :talking="e.talking.value" :busy="e.asking.value"
                          :failure="e.askFailure.value" @open="e.open" @close="e.close" @ask="e.ask" />
    </div>
  </AppPage>
</template>
