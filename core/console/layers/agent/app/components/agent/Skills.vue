<script setup lang="ts">
// An agent's skills (ADR 0066): those installed on it, each with its use (calls, the last one, or « jamais utilisé »), the catalogue of the
// libraries the instance plugs in, from which the Director installs, the skill explored before it is (its SKILL.md and files), and the
// libraries themselves, where a source (owner/repo, a Git address, a folder) is plugged in. Presenter: the page acts (useAgentSkills).
import type { LibrarySkill, SkillDetail, SkillSource, SkillUsage } from "../../utils/agentSkills";

defineProps<{
  usage: SkillUsage[]; catalogue: LibrarySkill[]; sources: SkillSource[]; detail: SkillDetail | null; open: string; busy?: boolean; error?: string;
}>();
const source = defineModel<string>("source", { default: "" });
defineEmits<{ install: [names: string[]]; uninstall: [names: string[]]; explore: [name: string]; plug: [source: string]; unplug: [source: string]; update: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const COLUMNS = computed<TableColumn[]>(() => [{ id: "name", label: t("agent.col.skill") }, { id: "use", label: t("agent.col.usage") }, { id: "act", label: "" }]);
const rowAttrs = () => ({ "data-test": "agent-skill" });
const { zone } = useFormat();
</script>

<template>
  <div class="agent-skills" data-test="agent-skills">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="agent-skills-error">{{ error }}</BaseNotice>
    <BaseNotice tone="info" icon="i-lucide-info">
      {{ $t('agent.skills.info') }}
    </BaseNotice>
    <section>
      <h3 class="agent-costs__head">{{ $t('agent.skills.installed') }}</h3>
      <BaseTable v-if="usage.length" :rows="usage" :columns="COLUMNS" :row-key="(u) => u.name" :row-attrs="rowAttrs" data-test="agent-skills-installed">
        <template #cell-name="{ row }">
          <button type="button" class="agent-skill-name" data-test="agent-skill-explore" @click="$emit('explore', row.name)">{{ row.name }}</button>
          <span v-if="!row.installed" class="agent-title">{{ $t('agent.skills.calledNotInstalled') }}</span>
          <span v-if="skillProblem(row)" class="agent-error" data-test="agent-skill-problem">{{ skillProblem(row, tongue) }}</span>
        </template>
        <template #cell-use="{ row }"><span data-test="agent-skill-use">{{ skillUse(row, zone, tongue) }}</span></template>
        <template #cell-act="{ row }">
          <UButton v-if="row.installed" size="xs" color="neutral" variant="outline" icon="i-lucide-trash-2" :label="$t('agent.skills.uninstall')" :disabled="busy" data-test="agent-skill-remove" @click="$emit('uninstall', [row.name])" />
        </template>
      </BaseTable>
      <BaseEmpty v-else>{{ $t('agent.skills.noneInstalled') }}</BaseEmpty>
    </section>
    <section>
      <h3 class="agent-costs__head">{{ $t('agent.skills.catalogue') }}</h3>
      <ul v-if="installable(catalogue).length" class="agent-skill-catalogue" role="list" data-test="agent-skills-catalogue">
        <li v-for="s in installable(catalogue)" :key="s.name" class="agent-skill-entry" data-test="agent-skill-entry">
          <button type="button" class="agent-skill-name" data-test="agent-skill-explore" @click="$emit('explore', s.name)">{{ s.name }}</button>
          <span class="agent-title">{{ s.description || "—" }} · {{ s.source }}</span>
          <UButton size="xs" icon="i-lucide-plus" :label="$t('agent.skills.install')" :disabled="busy" data-test="agent-skill-install" @click="$emit('install', [s.name])" />
        </li>
      </ul>
      <BaseEmpty v-else-if="!catalogue.length">{{ $t('agent.skills.noneInCatalogue') }}</BaseEmpty>
      <BaseEmpty v-else>{{ $t('agent.skills.allInstalled') }}</BaseEmpty>
    </section>
    <BaseFold v-if="detail" :title="$t('agent.skills.explore', { name: detail.name })" icon="i-lucide-book-open" data-test="agent-skill-detail">
      <p class="agent-title">{{ detail.description }} · {{ detail.source }}</p>
      <BaseMarkdown :text="detail.text" class="agent-instructions" />
      <p v-if="detail.files.length" class="agent-title" data-test="agent-skill-files">{{ $t('agent.skills.files', { files: detail.files.join(", ") }) }}</p>
      <UButton size="xs" color="neutral" variant="outline" :label="$t('agent.skills.close')" data-test="agent-skill-close" @click="$emit('explore', '')" />
    </BaseFold>
    <section>
      <h3 class="agent-costs__head">{{ $t('agent.skills.libraries') }}</h3>
      <ul v-if="sources.length" class="agent-skill-catalogue" role="list" data-test="agent-skills-sources">
        <li v-for="s in sources" :key="s.source" class="agent-skill-entry" data-test="agent-skill-source">
          <span>{{ sourceLine(s, tongue) }}</span>
          <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" :label="$t('agent.skills.unplug')" :disabled="busy" data-test="agent-source-remove" @click="$emit('unplug', s.source)" />
        </li>
      </ul>
      <BaseEmpty v-else>{{ $t('agent.skills.noLibrary') }}</BaseEmpty>
      <form class="agent-skill-plug" @submit.prevent="toSourceRequest(source) && $emit('plug', toSourceRequest(source))">
        <UInput v-model="source" :placeholder="$t('agent.skills.sourcePlaceholder')" data-test="agent-source-input" />
        <UButton type="submit" icon="i-lucide-plug" :label="$t('agent.skills.plug')" :disabled="busy || !toSourceRequest(source)" data-test="agent-source-add" />
        <UButton type="button" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="$t('agent.skills.update')" :disabled="busy" data-test="agent-source-update" @click="$emit('update')" />
      </form>
    </section>
  </div>
</template>
