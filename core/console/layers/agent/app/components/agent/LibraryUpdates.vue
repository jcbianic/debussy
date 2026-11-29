<script setup lang="ts">
// What the sources moved since the Director pulled it (ADR 0077 D2, ADR 0088): the skills whose library holds a newer version (from which to
// which version, the agents that will have it at their next assignment; applied one by one (all at once from the page's toolbar); what changes is read on the
// skill's page), the avatars whose image changed there (the two images side by side, replaced or kept) and the personas whose file did (replaced or kept; the cast stays as it is). Presenter: the page acts (useLibrary).
import type { LibrarySkill } from "../../utils/agentSkills";
import type { AgentListing, PersonaView } from "../../utils/assignments";
import type { AvatarView } from "../../utils/library";

// One group (a fold) a kind, titled and counted, each kind's gestures of one size (xs).
const props = defineProps<{ skills: LibrarySkill[]; avatars: AvatarView[]; personas?: PersonaView[]; agents?: AgentListing | null; busy?: boolean }>();
defineEmits<{ upgrade: [names: string[]]; replace: [name: string]; keep: [name: string]; replacePersona: [word: string]; keepPersona: [word: string] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section class="skills-section updates-groups" data-test="library-updates">
    <p v-if="skills.length || avatars.length || personas?.length" class="sources-help">{{ t("agent.libraryPage.updatesNote") }}</p>
    <BaseFold v-if="skills.length" name="library-updates-skills" :title="t('agent.libraryPage.viewSkills')" icon="i-lucide-sparkles" :count="skills.length">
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
    </BaseFold>
    <BaseFold v-if="avatars.length" name="library-updates-avatars" :title="t('agent.libraryPage.viewAvatars')" icon="i-lucide-image" :count="avatars.length">
      <p class="agent-title">{{ t("agent.libraryPage.updatesAvatars") }}</p>
      <ul class="skills-list" role="list">
        <li v-for="a in avatars" :key="a.name" class="skills-row" data-test="avatar-pending">
          <div class="skills-row__main">
            <span class="agent-skill-name">{{ a.name }}</span>
            <span class="agent-title">{{ a.source }}</span>
          </div>
          <AgentAvatarChange :name="a.name" :version="a.update" :busy="!!busy" @replace="$emit('replace', a.name)" @keep="$emit('keep', a.name)" />
        </li>
      </ul>
    </BaseFold>
    <BaseFold v-if="personas?.length" name="library-updates-personas" :title="t('agent.libraryPage.viewPersonas')" icon="i-lucide-drama" :count="personas.length">
      <p class="agent-title">{{ t("agent.libraryPage.updatesPersonas") }}</p>
      <ul class="skills-list" role="list">
        <li v-for="p in personas" :key="p.word" class="skills-row" data-test="persona-pending">
          <div class="skills-row__main">
            <span class="agent-skill-name">{{ p.name }}</span>
            <span class="agent-title">{{ p.source }} · {{ p.version }} → {{ p.update }}</span>
          </div>
          <span class="skills-row__acts">
            <UButton size="xs" icon="i-lucide-replace" :label="t('agent.avatarChange.replace')" :disabled="busy" data-test="persona-replace" @click="$emit('replacePersona', p.word)" />
            <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-check" :label="t('agent.avatarChange.keep')" :disabled="busy" data-test="persona-keep" @click="$emit('keepPersona', p.word)" />
          </span>
        </li>
      </ul>
    </BaseFold>
    <BaseEmpty v-if="!skills.length && !avatars.length && !personas?.length">{{ t("agent.libraryPage.upToDate") }}</BaseEmpty>
  </section>
</template>
