<script setup lang="ts">
// Orchestrator: a skill's page (ADR 0077). Its state and where it comes from in its meta; its acts as its state allows: pulled from its
// library, moved to its update, made the instance's own (copied into skills/, to edit), taken out of the catalogue (confirmed; refused
// while an agent installs it); its update or what its library did since, its SKILL.md (edited when it is the instance's), its files, and
// the agents it is installed on. Read when shown (the brick reads git): useSkill alone reads and acts; the agent/ component only shows.

const { t } = useI18n();
const tongue = useTongue();
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/skills" }, { param: "name", verbatim: true }] });
const route = useRoute();
const name = computed(() => String(route.params.name));
const skill = useSkill(name);
const s = computed(() => skill.detail.value?.skill);
const dropping = ref(false);
const drop = async () => { if (await skill.drop()) { dropping.value = false; await navigateTo("/library/skills"); } };
useHead({ title: name });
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
        <p class="agent-title">{{ t("agent.skillPage.dropNote", { what: s.state === "own" ? t("agent.skillPage.dropOwnNote") : t("agent.skillPage.dropNoteLibrary") }) }}</p>
      </BaseFormDialog>
    </template>
    <AgentSkill v-if="skill.detail.value" :detail="skill.detail.value" :agents="skill.agents.value" :busy="skill.busy.value" :error="dropping ? '' : skill.failure.value"
                @install="skill.install" @uninstall="skill.uninstall" @save="skill.edit" />
    <BaseNotice v-else-if="skill.failure.value" tone="bad" icon="i-lucide-circle-alert">{{ skill.failure.value }}</BaseNotice>
    <BaseEmpty v-else>{{ t("agent.skillPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
