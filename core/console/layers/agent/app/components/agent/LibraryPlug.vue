<script setup lang="ts">
// Plugging a source in, in two steps (ADR 0077, ADR 0088): the source the Director writes, read by the brick (a Git repository: cloned, what
// it offers listed); then, once `plugged` says it is, the skills, the avatars and the personas it offers, from which the Director picks those to pull (none:
// it stays plugged, giving nothing). Presenter: the page plugs and pulls (useLibrary).
import type { LibrarySkill } from "../../utils/agentSkills";
import type { PersonaView } from "../../utils/assignments";
import type { AvatarView, TemplateView } from "../../utils/library";

const { t } = useI18n();
const props = defineProps<{ plugged: string; offered: LibrarySkill[]; avatars: AvatarView[]; personas?: PersonaView[]; agents?: TemplateView[]; busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
const source = defineModel<string>("source", { default: "" });
const emit = defineEmits<{ plug: [source: string]; pull: [skills: string[], avatars: string[], personas: string[]] }>();
const skills = ref<string[]>([]);
const portraits = ref<string[]>([]);
const characters = ref<string[]>([]);
watch(() => props.plugged, () => { skills.value = []; portraits.value = []; characters.value = []; });
const toggled = (list: string[], name: string, on: boolean) => (on ? [...list, name] : list.filter((n) => n !== name));
const pickSkill = (name: string, on: boolean) => { skills.value = toggled(skills.value, name, on); };
const pickAvatar = (name: string, on: boolean) => { portraits.value = toggled(portraits.value, name, on); };
const pickPersona = (word: string, on: boolean) => { characters.value = toggled(characters.value, word, on); };
const submit = () => (props.plugged ? emit("pull", skills.value, portraits.value, characters.value) : emit("plug", toSourceRequest(source.value)));
const what = computed(() => [skills.value.length && t("agent.library.skills", { n: skills.value.length }), portraits.value.length && t("agent.library.avatars", { n: portraits.value.length }), characters.value.length && t("agent.library.personas", { n: characters.value.length })].filter(Boolean).join(" · "));
const label = computed(() => (!props.plugged ? t("agent.libraryPlug.read") : what.value ? t("agent.libraryPlug.pull", { what: what.value }) : t("agent.libraryPlug.close")));
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="plugged ? t('agent.libraryPlug.pullFrom', { source: plugged }) : t('agent.libraryPage.plug')" :trigger="t('agent.libraryPage.plug')" trigger-icon="i-lucide-plug"
                  :submit="label" :busy="busy" :error="error" :ready="!!plugged || !!toSourceRequest(source)" data-test="skills-plug-open" @submit="submit">
    <template v-if="!plugged">
      <p class="agent-title">{{ t("agent.libraryPlug.help") }}</p>
      <UInput v-model="source" :placeholder="t('agent.libraryPlug.placeholder')" :aria-label="t('agent.libraryPlug.library')" data-test="skills-plug-source" />
    </template>
    <template v-else>
      <p class="agent-title">{{ t("agent.libraryPlug.pulledHelp") }}</p>
      <ul v-if="offered.length" class="skills-list" role="list">
        <li v-for="s in offered" :key="s.name" data-test="skills-plug-offered">
          <BaseCheck :model-value="skills.includes(s.name)" @update:model-value="pickSkill(s.name, $event)"><b>{{ s.name }}</b> <span class="agent-title">{{ s.description }}</span></BaseCheck>
        </li>
      </ul>
      <ul v-if="avatars.length" class="skills-list" role="list">
        <li v-for="a in avatars" :key="a.name" data-test="library-plug-avatar">
          <BaseCheck :model-value="portraits.includes(a.name)" @update:model-value="pickAvatar(a.name, $event)">
            <img :src="avatarImage(a)" :alt="a.name" class="library-avatar__thumb" loading="lazy"><b>{{ a.name }}</b>
          </BaseCheck>
        </li>
      </ul>
      <ul v-if="personas?.length" class="skills-list" role="list">
        <li v-for="p in personas" :key="p.word" data-test="library-plug-persona">
          <BaseCheck :model-value="characters.includes(p.word)" @update:model-value="pickPersona(p.word, $event)">
            <img v-if="personaFace(p)" :src="personaFace(p)" alt="" class="library-avatar__thumb" loading="lazy"><b>{{ p.name }}</b>
            <span class="agent-title">{{ t("agent.libraryPlug.withAvatar") }}</span>
          </BaseCheck>
        </li>
      </ul>
      <div v-if="agents?.length" data-test="library-plug-agents">
        <p class="agent-title">{{ t("agent.libraryPlug.agents") }}</p>
        <ul class="skills-list" role="list">
          <li v-for="a in agents" :key="a.id" data-test="library-plug-agent"><b class="mono">{{ a.id }}</b></li>
        </ul>
      </div>
      <BaseEmpty v-if="!offered.length && !avatars.length && !personas?.length && !agents?.length">{{ t("agent.libraryPlug.nothing") }}</BaseEmpty>
    </template>
  </BaseFormDialog>
</template>
