<script setup lang="ts">
// Orchestrateur : l'instance qui tourne (son nom, sa version, celle de Debussy), sa session, qui la met en place et la tient à jour avec
// le Directeur, le redémarrage qui lui fait relire sa définition, et les mises à jour de Debussy, que le Directeur vérifie ici.
import { aboutFacts, displayName, upkeepNotice } from "../../utils/instance";

definePageMeta({ crumbs: [{ label: "Instance" }] });
const { ready, about, error, update, check, checking, failure } = useInstance();
const upkept = useInstanceUpkeep();
const { upkeep, draft, tell, telling, tellFailure, restart, restarting, restartFailure, apply, applying, applyFailure } = upkept;
await Promise.all([ready, upkept.ready]);
useHead({ title: () => `${displayName(about.value)} · Debussy` });
const notice = computed(() => upkeepNotice(upkeep.value));
</script>

<template>
  <AppPage>
    <template #title>{{ displayName(about) }}</template>
    <template v-if="about?.instance?.dev" #meta>
      <BaseMeta><BasePill tone="active" data-test="dev">instance de dev</BasePill></BaseMeta>
    </template>
    <template v-if="about?.instance" #actions>
      <InstanceRestart :busy="restarting" :restarting="!!upkeep?.restarting" @restart="restart" />
    </template>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="about">
      <BaseNotice v-if="notice" :tone="notice.tone" :icon="notice.tone === 'bad' ? 'i-lucide-circle-alert' : 'i-lucide-info'" data-test="upkeep-notice">
        {{ notice.text }}
      </BaseNotice>
      <BaseNotice v-if="restartFailure" tone="bad" icon="i-lucide-circle-alert">{{ restartFailure }}</BaseNotice>
      <BaseFacts :facts="aboutFacts(about)" data-test="about" />
      <InstanceSessionPanel v-if="about.instance" v-model="draft" :session="upkeep?.session ?? null" :busy="telling" :failure="tellFailure" @tell="tell" />
      <InstanceUpdatePanel :update="update" :busy="checking" :error="failure" :can-apply="!!about.instance && !!about.checkout" :applying="applying"
                           :updating="!!upkeep?.updating" :apply-error="applyFailure" @check="check" @apply="apply" />
    </template>
  </AppPage>
</template>
