<script setup lang="ts">

const { t } = useI18n();
const tongue = useTongue();
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/skills" }, { param: "name", verbatim: true }], reads: ({ params }) => { const read = agentLibraryReads(); return [read.skill(String(params.name)), read.candidates()]; } });
const route = useRoute();
const name = computed(() => String(route.params.name));
const skill = useSkill(name);
const s = computed(() => skill.detail.value?.skill);
const dropping = ref(false);
const lead = useLead();
const drop = async () => { const go = lead(); if (await skill.drop()) { dropping.value = false; await go("/library/skills"); } };
useHead({ title: name });
await skill.ready;
</script>

<template>
  <AppPage>
    <template #title>{{ name }}</template>
    <template v-if="s" #meta>
      <BaseMeta class="meta--fixed">
        <BasePill :tone="skillState(s, tongue).tone" data-test="skill-state">{{ skillState(s, tongue).label }}</BasePill>
        <BasePill v-if="s.update" tone="warn" outline>{{ skillUpdate(s, tongue) }}</BasePill>
        <span class="mono">{{ s.source }}{{ s.path ? ` · ${s.path}` : "" }}</span>
        <span>{{ s.description }}</span>
      </BaseMeta>
    </template>
    <template v-if="s" #actions>
      <UButton v-if="s.state === 'library'" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :loading="skill.busy.value" data-test="skill-pull" @click="skill.pull" />
      <UButton v-if="s.state === 'pulled' && s.update" icon="i-lucide-arrow-up" :label="t('agent.skillPage.upgradeTo', { update: s.update })" :loading="skill.busy.value" data-test="skill-upgrade" @click="skill.upgrade" />
      <UButton v-if="s.state === 'pulled'" color="neutral" variant="outline" icon="i-lucide-git-fork" :label="t('agent.skillPage.own')" :disabled="skill.busy.value" data-test="skill-own"
               :title="t('agent.skillPage.ownHint')" @click="skill.own" />
      <BaseFormDialog v-if="s.state !== 'library'" v-model:open="dropping" :title="s.state === 'own' ? t('agent.skillPage.dropOwnTitle', { name: s.name }) : t('agent.skillPage.dropTitle', { name: s.name })"
                      :trigger="s.state === 'own' ? t('agent.skillPage.dropOwn') : t('agent.skillPage.drop')" trigger-icon="i-lucide-trash-2" color="error" variant="outline"
                      :submit="s.state === 'own' ? t('agent.skillPage.dropOwnSubmit') : t('agent.skillPage.dropSubmit')" :busy="skill.busy.value" :error="dropping ? skill.failure.value : ''" data-test="skill-drop-open" @submit="drop">
        <p class="agent-title">{{ t("agent.skillPage.dropNote", { what: s.state === "own" ? t("agent.skillPage.dropOwnNote") : t("agent.skillPage.dropNoteLibrary") }) }} <BaseDraftLink v-if="s.state === 'own'" /></p>
      </BaseFormDialog>
    </template>
    <AgentSkill v-if="skill.detail.value" :detail="skill.detail.value" :agents="skill.agents.value" :busy="skill.busy.value" :error="(!dropping && skill.failure.value) || skill.agentsUnread.value"
                @install="skill.install" @uninstall="skill.uninstall" @save="skill.edit" />
    <BaseEmpty v-else-if="skill.missing.value" data-test="skill-missing">{{ t("agent.skillPage.missing", { name }) }} <NuxtLink to="/library/skills" class="link-button">{{ t("agent.skillPage.all") }}</NuxtLink></BaseEmpty>
    <BaseNotice v-else-if="skill.unread.value" tone="bad" icon="i-lucide-circle-alert" data-test="skill-unread">{{ skill.unread.value }}</BaseNotice>
    <BaseEmpty v-else>{{ t("agent.skillPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
