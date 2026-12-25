<script setup lang="ts">
// the icon is never disabled, so that « no agent » can be read
import type { LibrarySkill, SkillCandidate } from "../../utils/agentSkills";

const SEARCH_FROM = 8;
const props = defineProps<{ skill: LibrarySkill; candidates: SkillCandidate[] | undefined; busy?: boolean }>();   // undefined until the agents are read
const emit = defineEmits<{ install: [agent: string]; uninstall: [agent: string] }>();
const { t } = useI18n();
const text = ref("");
const shown = computed(() => candidatesMatching(props.candidates ?? [], text.value));
const tick = (agent: string, on: boolean) => (on ? emit("install", agent) : emit("uninstall", agent));
</script>

<template>
  <UPopover :content="{ side: 'bottom', align: 'end' }" :ui="{ content: 'holders-sheet' }">
    <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-user-plus" :aria-label="t('agent.libraryPage.installOn')" :title="t('agent.libraryPage.installOn')" data-test="install-trigger" />
    <template #content>
      <div class="holders-pop" data-test="install-pop">
        <template v-if="candidates?.length">
          <UInput v-if="candidates.length > SEARCH_FROM" v-model="text" icon="i-lucide-search" :placeholder="t('agent.libraryPage.installSearch')" :aria-label="t('agent.libraryPage.installSearch')" data-test="install-search" />
          <ul class="holders-pop__list" role="list">
            <li v-for="a in shown" :key="a.id" data-test="install-agent">
              <BaseCheck :model-value="skill.agents.includes(a.id)" :disabled="busy" @update:model-value="tick(a.id, $event)">{{ a.name }}</BaseCheck>
            </li>
          </ul>
          <p class="agent-title" data-test="install-note">{{ t("agent.skillPage.tickNote", { first: skill.state === "library" ? t("agent.skillPage.pulledFirst") : "" }) }} <BaseDraftLink /></p>
        </template>
        <BaseEmpty v-else>{{ candidates ? t("agent.libraryPage.installNoAgent") : "…" }}</BaseEmpty>
      </div>
    </template>
  </UPopover>
</template>
