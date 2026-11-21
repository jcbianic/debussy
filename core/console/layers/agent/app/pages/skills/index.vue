<script setup lang="ts">
// Orchestrator: the page Skills of the instance (ADR 0077, variant A of the prototype). Its tabs, kept in the URL: the catalogue (every
// skill of the libraries and of skills/, its state, its agents; one a library offers pulled from here), the libraries (plugged in two
// steps: the source, then the skills to pull; unplugged), and the updates of the skills pulled (applied one by one or all at once).
// « Vérifier » reads the libraries again; « Écrire un skill » makes one in skills/ and opens its page. Read when shown, never polled
// (the brick reads git): useSkills alone reads and acts; the agent/ components only show.
import type { SkillsTab } from "../../utils/agentSkills";

definePageMeta({ crumbs: [{ label: tk("agent.skills") }] });
const route = useRoute();
const router = useRouter();
const tab = computed(() => skillsTab(route.query));
const showTab = (t: SkillsTab) => router.replace({ query: skillsTabQuery(t) });
const skills = useSkills();
const catalogue = computed(() => skills.catalogue.value ?? []);
const sources = computed(() => skills.sources.value ?? []);
const tabs = computed(() => skillsTabs(catalogue.value, sources.value));

const plugging = ref(false);
const source = ref("");
const plugged = ref("");
const plug = async (s: string) => { if (await skills.plug(s)) plugged.value = s; };
const pullOffered = async (names: string[]) => {
  if (names.length && !(await skills.pull(names))) return;
  plugging.value = false;
};
watch(plugging, (open) => { if (!open) { plugged.value = ""; source.value = ""; } });

const writing = ref(false);
const write = async (name: string, description: string) => {
  const made = await skills.write(name, description);
  if (made) { writing.value = false; await navigateTo(skillPath(made.skill.name)); }
};
const { t: say } = useI18n();
useHead({ title: () => say("agent.skills") });
</script>

<template>
  <AppPage>
    <template #title>Skills</template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span>{{ sources.length }} bibliothèque(s)</span><span>{{ skillsHeld(catalogue).length }} skill(s) de l'instance ou tirés</span></BaseMeta>
    </template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" label="Vue des skills" data-test="skills-tab" @update:model-value="showTab" />
      <UButton color="neutral" variant="outline" icon="i-lucide-refresh-cw" label="Vérifier" :loading="skills.busy.value" data-test="skills-check" title="Relire les bibliothèques : leurs mises à jour" @click="skills.check" />
      <AgentSkillWrite v-model:open="writing" :busy="skills.busy.value" :error="writing ? skills.failure.value : ''" @write="write" />
      <AgentSkillPlug v-model:open="plugging" v-model:source="source" :plugged="plugged" :offered="skillsOffered(catalogue, plugged)"
                      :busy="skills.busy.value" :error="plugging ? skills.failure.value : ''" @plug="plug" @pull="pullOffered" />
    </template>
    <BaseNotice v-if="skills.failure.value && !plugging && !writing" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <template v-if="skills.catalogue.value && skills.sources.value">
      <AgentSkillsCatalogue v-if="tab === 'catalogue'" :catalogue="catalogue" :busy="skills.busy.value" @pull="(name) => skills.pull([name])" />
      <AgentSkillsLibraries v-else-if="tab === 'libraries'" :sources="sources" :busy="skills.busy.value" @unplug="skills.unplug" />
      <AgentSkillsUpdates v-else :updates="skillUpdates(catalogue)" :busy="skills.busy.value" @upgrade="skills.upgrade" />
    </template>
    <BaseEmpty v-else>Lecture des bibliothèques…</BaseEmpty>
  </AppPage>
</template>
