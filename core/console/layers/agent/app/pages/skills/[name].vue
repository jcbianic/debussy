<script setup lang="ts">
// Orchestrator: a skill's page (ADR 0077). Its state and where it comes from in its meta; its acts as its state allows: pulled from its
// library, moved to its update, made the instance's own (copied into skills/, to edit), taken out of the catalogue (confirmed; refused
// while an agent installs it); its update or what its library did since, its SKILL.md (edited when it is the instance's), its files, and
// the agents it is installed on. Read when shown (the brick reads git): useSkill alone reads and acts; the agent/ component only shows.

definePageMeta({ crumbs: [{ label: tk("agent.skills"), to: "/skills" }, { param: "name" }] });
const route = useRoute();
const name = computed(() => String(route.params.name));
const skill = useSkill(name);
const s = computed(() => skill.detail.value?.skill);
const dropping = ref(false);
const drop = async () => { if (await skill.drop()) { dropping.value = false; await navigateTo("/skills"); } };
useHead({ title: name });
</script>

<template>
  <AppPage>
    <template #title>{{ name }}</template>
    <template v-if="s" #meta>
      <BaseMeta class="meta--fixed">
        <BasePill :tone="skillState(s).tone" data-test="skill-state">{{ skillState(s).label }}</BasePill>
        <BasePill v-if="s.update" tone="warn" outline>{{ skillUpdate(s) }}</BasePill>
        <span class="mono">{{ s.source }}{{ s.path ? ` · ${s.path}` : "" }}</span>
        <span>{{ s.description }}</span>
      </BaseMeta>
    </template>
    <template v-if="s" #actions>
      <UButton v-if="s.state === 'library'" icon="i-lucide-download" label="Tirer" :loading="skill.busy.value" data-test="skill-pull" @click="skill.pull" />
      <UButton v-if="s.state === 'pulled' && s.update" icon="i-lucide-arrow-up" :label="`Mettre à jour vers ${s.update}`" :loading="skill.busy.value" data-test="skill-upgrade" @click="skill.upgrade" />
      <UButton v-if="s.state === 'pulled'" color="neutral" variant="outline" icon="i-lucide-git-fork" label="Faire sien" :disabled="skill.busy.value" data-test="skill-own"
               title="Le copier dans skills/ de l'instance pour le modifier : il ne suivra plus sa bibliothèque" @click="skill.own" />
      <BaseFormDialog v-if="s.state !== 'library'" v-model:open="dropping" :title="s.state === 'own' ? `Supprimer skills/${s.name} ?` : `Retirer ${s.name} du catalogue ?`"
                      :trigger="s.state === 'own' ? 'Supprimer' : 'Retirer'" trigger-icon="i-lucide-trash-2" color="error" variant="outline"
                      :submit="s.state === 'own' ? 'Supprimer son dossier' : 'Retirer sa ligne de skills.toml'" :busy="skill.busy.value" :error="dropping ? skill.failure.value : ''" data-test="skill-drop-open" @submit="drop">
        <p class="agent-title">{{ s.state === "own" ? "Son dossier est supprimé du dépôt de l'instance (committez-le)." : "Sa ligne de skills.toml s'en va ; sa bibliothèque le propose toujours." }} Refusé tant qu'un agent l'a installé.</p>
      </BaseFormDialog>
    </template>
    <AgentSkill v-if="skill.detail.value" :detail="skill.detail.value" :agents="skill.agents.value" :busy="skill.busy.value" :error="dropping ? '' : skill.failure.value"
                @install="skill.install" @uninstall="skill.uninstall" @save="skill.edit" />
    <BaseNotice v-else-if="skill.failure.value" tone="bad" icon="i-lucide-circle-alert">{{ skill.failure.value }}</BaseNotice>
    <BaseEmpty v-else>Lecture du skill…</BaseEmpty>
  </AppPage>
</template>
