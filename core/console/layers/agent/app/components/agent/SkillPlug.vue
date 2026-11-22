<script setup lang="ts">
// Plugging a library in, in two steps (ADR 0077): the source the Director writes, read by the brick (a Git repository: cloned, its skills
// listed); then, once `plugged` says it is, the skills it offers, from which the Director picks those to pull (none: it stays plugged,
// giving nothing). Presenter: the page plugs and pulls (useLibrary).
import type { LibrarySkill } from "../../utils/agentSkills";

const { t } = useI18n();
const props = defineProps<{ plugged: string; offered: LibrarySkill[]; busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
const source = defineModel<string>("source", { default: "" });
const emit = defineEmits<{ plug: [source: string]; pull: [names: string[]] }>();
const picked = ref<string[]>([]);
watch(() => props.plugged, () => { picked.value = []; });
const pick = (name: string, on: boolean) => { picked.value = on ? [...picked.value, name] : picked.value.filter((n) => n !== name); };
const submit = () => (props.plugged ? emit("pull", picked.value) : emit("plug", toSourceRequest(source.value)));
const label = computed(() => (!props.plugged ? t("agent.skillPlug.read") : picked.value.length ? t("agent.skillPlug.pull", { n: picked.value.length }) : t("agent.skillPlug.close")));
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="plugged ? t('agent.skillPlug.pullFrom', { source: plugged }) : t('agent.libraryPage.plug')" :trigger="t('agent.libraryPage.plug')" trigger-icon="i-lucide-plug"
                  :submit="label" :busy="busy" :error="error" :ready="!!plugged || !!toSourceRequest(source)" data-test="skills-plug-open" @submit="submit">
    <template v-if="!plugged">
      <p class="agent-title">{{ t("agent.skillPlug.help") }}</p>
      <UInput v-model="source" :placeholder="t('agent.skillPlug.placeholder')" :aria-label="t('agent.skillPlug.library')" data-test="skills-plug-source" />
    </template>
    <template v-else>
      <p class="agent-title">{{ t("agent.skillPlug.pulledHelp") }}</p>
      <ul v-if="offered.length" class="skills-list" role="list">
        <li v-for="s in offered" :key="s.name" data-test="skills-plug-offered">
          <BaseCheck :model-value="picked.includes(s.name)" @update:model-value="pick(s.name, $event)"><b>{{ s.name }}</b> <span class="agent-title">{{ s.description }}</span></BaseCheck>
        </li>
      </ul>
      <BaseEmpty v-else>{{ t("agent.skillPlug.nothing") }}</BaseEmpty>
    </template>
  </BaseFormDialog>
</template>
