<script setup lang="ts">
// A skill (ADR 0077): what its update changes (or what its library changed since the instance made it its own) and the agents it would
// reach, its SKILL.md (edited here when it is the instance's), its files, and the agents it is installed on, ticked to install or untick
// to uninstall. Presenter: the page acts (useSkill).
import type { SkillCandidate, SkillDetail } from "../../utils/agentSkills";

const { t } = useI18n();
const props = defineProps<{ detail: SkillDetail; agents: SkillCandidate[]; busy?: boolean; error?: string }>();
const emit = defineEmits<{ install: [agent: string]; uninstall: [agent: string]; save: [text: string] }>();
const skillFile = "SKILL.md";
const editing = ref(false);
const draft = ref("");
const edit = () => { draft.value = props.detail.text; editing.value = true; };
const save = () => { emit("save", draft.value); editing.value = false; };
const nameOf = (id: string) => props.agents.find((a) => a.id === id)?.name ?? id;
const tick = (agent: string, on: boolean) => (on ? emit("install", agent) : emit("uninstall", agent));
</script>

<template>
  <div class="skills-section" data-test="skill">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="skill-error">{{ error }}</BaseNotice>
    <div class="skill-page">
    <div class="skill-page__main">
      <section v-if="detail.diff.length" class="skills-section" data-test="skill-update">
        <h3 class="agent-costs__head">{{ detail.skill.state === "pulled" ? t("agent.skillPage.updateTitle", { from: detail.skill.version, to: detail.skill.update }) : t("agent.skillPage.changedSince", { library: detail.skill.origin.split("@")[0] }) }}</h3>
        <BaseNotice v-if="detail.skill.state === 'pulled'" :tone="detail.skill.agents.length ? 'warn' : 'info'" icon="i-lucide-arrow-up-circle">
          {{ detail.skill.agents.length ? t("agent.skillPage.installedOn", { agents: detail.skill.agents.map(nameOf).join(", "), version: detail.skill.version }) : t("agent.skillPage.installedNowhere") }}
        </BaseNotice>
        <BaseNotice v-else tone="info" icon="i-lucide-info">{{ t("agent.skillPage.nothingApplied") }}</BaseNotice>
        <BaseDiff :lines="detail.diff" />
      </section>
      <section class="skills-section" data-test="skill-text">
        <div class="skills-toolbar">
          <h3 class="agent-costs__head">{{ skillFile }}</h3>
          <template v-if="detail.skill.state === 'own'">
            <UButton v-if="!editing" size="xs" color="neutral" variant="outline" icon="i-lucide-pencil" :label="t('agent.skillPage.edit')" data-test="skill-edit" @click="edit" />
            <template v-else>
              <UButton size="xs" icon="i-lucide-save" :label="t('agent.skillPage.save')" :disabled="busy" data-test="skill-save" @click="save" />
              <UButton size="xs" color="neutral" variant="ghost" :label="t('agent.skillPage.cancel')" @click="editing = false" />
            </template>
          </template>
        </div>
        <UTextarea v-if="editing" v-model="draft" data-editor :rows="20" class="agent-documents__editor" :aria-label="t('agent.skillPage.draft')" data-test="skill-draft" />
        <BaseMarkdown v-else :text="skillBody(detail.text)" class="agent-instructions" />
        <p v-if="detail.files.length" class="agent-title" data-test="skill-files">{{ t("agent.skills.files", { files: detail.files.join(", ") }) }}</p>
      </section>
    </div>
    <section class="skills-section skill-page__agents" data-test="skill-agents">
      <h3 class="agent-costs__head">{{ t("agent.skillPage.agents") }}</h3>
      <ul v-if="agents.length" class="skills-list" role="list">
        <li v-for="a in agents" :key="a.id" data-test="skill-agent">
          <BaseCheck :model-value="detail.skill.agents.includes(a.id)" :disabled="busy" @update:model-value="tick(a.id, $event)">{{ a.name }}</BaseCheck>
        </li>
      </ul>
      <BaseEmpty v-else>{{ t("agent.skillPage.noAgent") }}</BaseEmpty>
      <p class="agent-title">{{ t("agent.skillPage.tickNote", { first: detail.skill.state === "library" ? t("agent.skillPage.pulledFirst") : "" }) }}</p>
    </section>
    </div>
  </div>
</template>
