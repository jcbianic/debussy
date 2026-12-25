<script setup lang="ts">
definePageMeta({ crumbs: [{ label: tk("instance.extensions") }], reads: () => { const read = instanceReads(); return [read.extensions(), read.upkeep()]; } });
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
const settings = computed(() => Object.fromEntries((useAppConfig().extensionNav ?? []).filter((n) => n.settings).map((n) => [n.extension, n.settings!])));
onMounted(() => { void e.refresh(); });
const restart = computed(() => instanceExtensionsRestart(upkeep.value, tongue.value));
</script>

<template>
  <AppPage :rail-label="t('instance.extensions')">
    <template #title>{{ t("instance.extensions") }}</template>
    <template #meta>
      <BaseMeta data-test="extensions-meta">
        <span>{{ instanceExtensionsSaid(e.extensions.value, tongue) }}</span><span class="mono">{{ t("instance.extension.table") }}</span>
        <InstanceAgentPill :persona="steward.persona.value" post="instance-steward" />
      </BaseMeta>
    </template>
    <BaseNotice v-if="!about?.instance" icon="i-lucide-info"><i18n-t keypath="instance.bare" tag="span"><template #file><code>{{ INSTANCE_FILE }}</code></template></i18n-t></BaseNotice>
    <div v-else class="instance-page">
      <i18n-t keypath="instance.extension.intro" tag="p" class="instance-extensions__intro"><template #file><code>{{ INSTANCE_FILE }}</code></template></i18n-t>
      <InstanceTransition v-if="transition" :transition="transition" :phase="upkeep?.phase ?? null" :clock="clock" @dismiss="upkept.dismiss" />
      <BaseNotice v-for="f in [e.unreadable.value, restartFailure].filter(Boolean)" :key="f" tone="bad" icon="i-lucide-circle-alert">{{ f }}</BaseNotice>
      <div v-if="restart && !transition" class="notice" data-tone="warn" role="status" data-test="extensions-restart-needed">
        <UIcon name="i-lucide-rotate-cw" class="icon-m" />
        <i18n-t keypath="instance.extension.restartNeed" tag="span" class="instance-extensions__need"><template #need><b>{{ t("instance.extension.restartRequired") }}</b></template><template #what>{{ restart }}</template></i18n-t>
        <InstanceRestart :busy="restarting" :restarting="instanceBusy(upkeep, 'restart')" @restart="upkept.restart" />
      </div>
      <InstanceExtensions v-model="e.draft.value" v-model:files="e.files.value" :extensions="e.extensions.value" :talking="e.talking.value" :busy="e.asking.value"
                          :failure="e.askFailure.value" :settings="settings" @open="e.open" @close="e.close" @ask="e.ask" />
    </div>
  </AppPage>
</template>
