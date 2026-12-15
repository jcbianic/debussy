<script setup lang="ts">
// Orchestrator: the Extensions page (ADR 0057). What the instance declares and how each loaded, read as it started; and a conversation
// with the agent that manages them (the instance steward: its pill, here and in the session the page opens), by extension or in general.
// Turning one on or off, installing, repairing: said to the agent, which edits debussy.toml; the console never does. A change applies at
// the restart: the page says so when the file differs from what runs, and offers it (confirmed).
definePageMeta({ crumbs: [{ label: tk("instance.extensions") }] });
const { t } = useI18n();
const tongue = useTongue();
useHead({ title: () => t("instance.extensions") });
const e = useInstanceExtensions();
const upkept = useInstanceUpkeep();
const steward = useInstanceSteward();
const { about, ready: aboutReady } = useInstance();
const { upkeep, transition, restarting, restartFailure } = upkept;
await Promise.all([e.ready, upkept.ready, steward.ready, aboutReady]);
const now = useNow();
const clock = () => now.value;   // the transition words its times from it, a getter that does not change
const settings = computed(() => Object.fromEntries((useAppConfig().extensionNav ?? []).filter((n) => n.settings).map((n) => [n.extension, n.settings!])));   // where each extension's settings are, as its layer declares
onMounted(() => { void e.refresh(); });
const restart = computed(() => instanceExtensionsRestart(upkeep.value, tongue.value));
</script>

<template>
  <AppPage :rail-label="t('instance.extensions')">
    <template #title>{{ t("instance.extensions") }}</template>
    <template #meta>
      <BaseMeta data-test="extensions-meta">
        <span>{{ instanceExtensionsSaid(e.extensions.value ?? [], tongue) }}</span><span class="mono">{{ t("instance.extension.table") }}</span>
        <InstanceAgentPill :persona="steward.persona.value" post="instance-steward" />
      </BaseMeta>
    </template>
    <BaseNotice v-if="!about?.instance" icon="i-lucide-info"><i18n-t keypath="instance.bare" tag="span"><template #file><code>{{ INSTANCE_FILE }}</code></template></i18n-t></BaseNotice>
    <div v-else class="instance-page">
      <i18n-t keypath="instance.extension.intro" tag="p" class="instance-extensions__intro"><template #file><code>{{ INSTANCE_FILE }}</code></template></i18n-t>
      <InstanceTransition v-if="transition" :transition="transition" :phase="upkeep?.phase ?? null" :clock="clock" @dismiss="upkept.dismiss" />
      <BaseNotice v-if="restartFailure" tone="bad" icon="i-lucide-circle-alert">{{ restartFailure }}</BaseNotice>
      <div v-if="restart && !transition" class="notice" data-tone="warn" role="status" data-test="extensions-restart-needed">
        <UIcon name="i-lucide-rotate-cw" class="icon-m" />
        <i18n-t keypath="instance.extension.restartNeed" tag="span" class="instance-extensions__need"><template #need><b>{{ t("instance.extension.restartRequired") }}</b></template><template #what>{{ restart }}</template></i18n-t>
        <InstanceRestart :busy="restarting" :restarting="instanceBusy(upkeep, 'restart')" @restart="upkept.restart" />
      </div>
      <InstanceExtensions v-model="e.draft.value" v-model:files="e.files.value" :extensions="e.extensions.value ?? []" :talking="e.talking.value" :busy="e.asking.value"
                          :failure="e.askFailure.value" :settings="settings" @open="e.open" @close="e.close" @ask="e.ask" />
    </div>
  </AppPage>
</template>
