<script setup lang="ts">
// An agent's skills (ADR 0066, ADR 0076): those installed on it, each with its use (calls, the last one, or « jamais utilisé »), and the
// instance's catalogue, from which the Director installs (one a library offers is pulled first), a skill explored before it is (its
// SKILL.md and files). The libraries, the pulls and the updates are the page Skills'. Presenter: the page acts (useAgentSkills).
import type { LibrarySkill, SkillDetail, SkillUsage } from "../../utils/agentSkills";

defineProps<{ usage: SkillUsage[]; catalogue: LibrarySkill[]; detail: SkillDetail | null; open: string; busy?: boolean; error?: string }>();
defineEmits<{ install: [names: string[]]; uninstall: [names: string[]]; explore: [name: string] }>();
const COLUMNS: TableColumn[] = [{ id: "name", label: "Skill" }, { id: "use", label: "Usage" }, { id: "act", label: "" }];
const rowAttrs = () => ({ "data-test": "agent-skill" });
const { zone } = useFormat();
</script>

<template>
  <div class="agent-skills" data-test="agent-skills">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="agent-skills-error">{{ error }}</BaseNotice>
    <BaseNotice tone="info" icon="i-lucide-info">
      Une session de l'agent n'a que ces skills, jamais ceux du dépôt où elle travaille. Un changement vaut pour les affectations nées après ; le fichier de l'agent est écrit, à committer.
      Les bibliothèques et les mises à jour se gèrent sur la page <NuxtLink to="/skills" class="agent-skill-name" data-test="agent-skills-page">Skills</NuxtLink>.
    </BaseNotice>
    <section>
      <h3 class="agent-costs__head">Installés</h3>
      <BaseTable v-if="usage.length" :rows="usage" :columns="COLUMNS" :row-key="(u) => u.name" :row-attrs="rowAttrs" data-test="agent-skills-installed">
        <template #cell-name="{ row }">
          <button type="button" class="agent-skill-name" data-test="agent-skill-explore" @click="$emit('explore', row.name)">{{ row.name }}</button>
          <span v-if="!row.installed" class="agent-title">appelé sans être installé</span>
          <span v-if="skillProblem(row)" class="agent-error" data-test="agent-skill-problem">{{ skillProblem(row) }}</span>
        </template>
        <template #cell-use="{ row }"><span data-test="agent-skill-use">{{ skillUse(row, zone) }}</span></template>
        <template #cell-act="{ row }">
          <UButton v-if="row.installed" size="xs" color="neutral" variant="outline" icon="i-lucide-trash-2" label="Désinstaller" :disabled="busy" data-test="agent-skill-remove" @click="$emit('uninstall', [row.name])" />
        </template>
      </BaseTable>
      <BaseEmpty v-else>Aucun skill installé : l'agent n'a que ceux de Claude Code.</BaseEmpty>
    </section>
    <section>
      <h3 class="agent-costs__head">Catalogue</h3>
      <ul v-if="installable(catalogue).length" class="agent-skill-catalogue" role="list" data-test="agent-skills-catalogue">
        <li v-for="s in installable(catalogue)" :key="s.name" class="agent-skill-entry" data-test="agent-skill-entry">
          <button type="button" class="agent-skill-name" data-test="agent-skill-explore" @click="$emit('explore', s.name)">{{ s.name }}</button>
          <BasePill :tone="skillState(s).tone">{{ skillState(s).label }}</BasePill>
          <span class="agent-title">{{ s.description || "—" }} · {{ s.source }}</span>
          <UButton size="xs" icon="i-lucide-plus" label="Installer" :disabled="busy" data-test="agent-skill-install" @click="$emit('install', [s.name])" />
        </li>
      </ul>
      <BaseEmpty v-else-if="!catalogue.length">Aucun skill : branchez une bibliothèque sur la page Skills.</BaseEmpty>
      <BaseEmpty v-else>Tous les skills du catalogue sont installés.</BaseEmpty>
    </section>
    <BaseFold v-if="detail" :title="`Explorer : ${detail.skill.name}`" icon="i-lucide-book-open" data-test="agent-skill-detail">
      <p class="agent-title">{{ detail.skill.description }} · {{ detail.skill.source }}</p>
      <BaseMarkdown :text="skillBody(detail.text)" class="agent-instructions" />
      <p v-if="detail.files.length" class="agent-title" data-test="agent-skill-files">Fichiers : {{ detail.files.join(", ") }}</p>
      <UButton size="xs" color="neutral" variant="outline" label="Fermer" data-test="agent-skill-close" @click="$emit('explore', '')" />
    </BaseFold>
  </div>
</template>
