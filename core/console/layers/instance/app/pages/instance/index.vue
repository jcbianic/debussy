<script setup lang="ts">
// Orchestrator: the instance that runs (its name, its version, Debussy's), its session, which sets it up and keeps it up to date with
// the Director, the restart that makes it read its definition again, its boards (a page apart), and Debussy's updates, which the
// Director checks here.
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
      <InstanceBoards v-if="about.instance" />
      <InstanceUpdatePanel :update="update" :busy="checking" :error="failure" :can-apply="!!about.instance && !!about.checkout" :applying="applying"
                           :updating="!!upkeep?.updating" :apply-error="applyFailure" @check="check" @apply="apply" />
    </template>
  </AppPage>
</template>
