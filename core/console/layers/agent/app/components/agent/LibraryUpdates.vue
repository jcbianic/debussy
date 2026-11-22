<script setup lang="ts">
// What the sources moved since the Director pulled it (ADR 0077 D2, ADR 0088): the skills whose library holds a newer version (from which to
// which version, the agents that will have it at their next assignment; applied one by one or all at once; what changes is read on the
// skill's page), and the avatars whose image changed there (the two images side by side, replaced or kept). Presenter: the page acts (useLibrary).
import type { LibrarySkill } from "../../utils/agentSkills";
import type { AgentListing } from "../../utils/assignments";
import type { AvatarView } from "../../utils/library";

const props = defineProps<{ skills: LibrarySkill[]; avatars: AvatarView[]; agents?: AgentListing | null; busy?: boolean }>();
defineEmits<{ upgrade: [names: string[]]; replace: [name: string]; keep: [name: string] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section class="skills-section" data-test="library-updates">
    <section v-if="skills.length" class="skills-section" data-test="library-updates-skills">
      <div class="skills-toolbar">
        <span class="agent-title">{{ t("agent.libraryPage.updatesNote") }}</span>
        <UButton icon="i-lucide-arrow-up-circle" :label="t('agent.libraryPage.upgradeAll', { n: skills.length })" :disabled="busy" data-test="skills-upgrade-all" @click="$emit('upgrade', [])" />
      </div>
      <ul class="skills-list" role="list">
        <li v-for="s in skills" :key="s.name" class="skills-row" data-test="skills-pending">
          <div class="skills-row__main">
            <NuxtLink :to="skillPath(s.name)" class="agent-skill-name">{{ s.name }}</NuxtLink>
            <span class="agent-title">{{ s.source }} · {{ skillUpdate(s, tongue) }} · {{ skillAgents(s, props.agents, tongue) }}</span>
          </div>
          <span class="skills-row__acts">
            <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-file-diff" :label="t('agent.libraryPage.seeChange')" :to="skillPath(s.name)" />
            <UButton size="xs" icon="i-lucide-arrow-up" :label="t('agent.skills.update')" :disabled="busy" data-test="skills-upgrade" @click="$emit('upgrade', [s.name])" />
          </span>
        </li>
      </ul>
    </section>
    <section v-if="avatars.length" class="skills-section" data-test="library-updates-avatars">
      <span class="agent-title">{{ t("agent.libraryPage.updatesAvatars") }}</span>
      <ul class="skills-list" role="list">
        <li v-for="a in avatars" :key="a.name" class="skills-row" data-test="avatar-pending">
          <div class="skills-row__main">
            <span class="agent-skill-name">{{ a.name }}</span>
            <span class="agent-title">{{ a.source }}</span>
          </div>
          <AgentAvatarChange :name="a.name" :version="a.update" :busy="!!busy" @replace="$emit('replace', a.name)" @keep="$emit('keep', a.name)" />
        </li>
      </ul>
    </section>
    <BaseEmpty v-if="!skills.length && !avatars.length">{{ t("agent.libraryPage.upToDate") }}</BaseEmpty>
  </section>
</template>
