<script setup lang="ts">
// A skill read in a dialog (ADR 0066): its head (name, state, source and folder, whole description), its SKILL.md without its head and its files,
// the Library's page in its foot and the act the page gives it. What it says of the skill comes from the agent's own line (`skill`), never from
// `detail.skill`, which the gateway reads with no agent and which is stale after a pull. Presenter: the page reads and acts (useAgentSkills).
import type { LibrarySkill, SkillDetail } from "../../utils/agentSkills";

defineProps<{ skill: LibrarySkill; detail: SkillDetail | null; readError?: string; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ retry: [] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <UModal v-model:open="open" :title="skill.name" :description="skill.description" :ui="{ content: 'agent-skill-screen' }"
          :content="{ onCloseAutoFocus: (e: Event) => e.preventDefault() }">
    <template #body>
      <div class="agent-skill-screen__body" data-test="skill-screen">
        <div class="agent-skill-screen__head" data-test="skill-screen-head">
          <BasePill :tone="skillState(skill, tongue).tone">{{ skillState(skill, tongue).label }}</BasePill>
          <span class="agent-skill-card__source">{{ skill.folder ? `${skill.source} / ${skill.folder}` : skill.source }}</span>
          <slot name="meta" />
        </div>
        <p v-if="skill.description" class="agent-title">{{ skill.description }}</p>
        <BaseNotice v-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="skill-screen-error">{{ error }}</BaseNotice>
        <template v-if="detail">
          <div data-test="skill-screen-body">
            <BaseMarkdown :text="skillBody(detail.text)" class="agent-instructions" />
          </div>
          <p v-if="detail.files.length" class="agent-title" data-test="skill-screen-files">{{ t("agent.skills.files", { files: detail.files.join(", ") }) }}</p>
        </template>
        <BaseNotice v-else-if="readError" tone="bad" icon="i-lucide-circle-alert" data-test="skill-screen-read-error">
          {{ readError }}
          <UButton size="xs" color="neutral" variant="outline" :label="t('agent.skills.retry')" data-test="skill-screen-retry" @click="$emit('retry')" />
        </BaseNotice>
        <p v-else class="agent-title" aria-busy="true" data-test="skill-screen-reading">{{ t("agent.skillPage.reading") }}</p>
        <div class="agent-skill-screen__foot">
          <NuxtLink :to="skillPath(skill.name)" class="agent-skill-name" data-test="skill-screen-library">{{ t("agent.skills.openLibrary") }}</NuxtLink>
          <slot name="act" />
        </div>
      </div>
    </template>
  </UModal>
</template>
