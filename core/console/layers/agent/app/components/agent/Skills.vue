<script setup lang="ts">
// An agent's skills (ADR 0066, ADR 0077): cards in two groups, those installed on it (with their use, calls and the last one, or « jamais utilisé »)
// then those to install from the instance's catalogue (one a library offers is pulled first), a skill read in a dialog before it is (its SKILL.md and
// files), where it is installed or not too, the dialog staying open. The sources, the pulls and the updates are the page Library's. Presenter: the page acts (useAgentSkills).
import type { LibrarySkill, SkillDetail, SkillUsage } from "../../utils/agentSkills";

const props = defineProps<{ usage: SkillUsage[]; catalogue: LibrarySkill[]; detail: SkillDetail | null; open: string; busy?: boolean; error?: string; readError?: string }>();
defineEmits<{ install: [names: string[]]; uninstall: [names: string[]]; explore: [name: string]; unlock: [name: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
// What the Director typed and chose stays the presenter's, out of the address, as in the Library's catalogue.
const text = ref("");
const source = ref("all");
const cards = computed(() => agentSkillCards(props.catalogue, props.usage));
const groups = computed(() => agentSkillGroups(cards.value, text.value, source.value));
const options = computed(() => agentSkillSources(cards.value, text.value).map((o) => ({
  id: o.id, label: o.id === "all" ? t("agent.skills.sourceAll") : o.id === "skills/" ? t("agent.skills.sourceOwn") : o.label, tag: String(o.count),
})));
const filtering = computed(() => !!text.value.trim() || source.value !== "all");
const clear = () => { text.value = ""; source.value = "all"; };
const sections = computed(() => [
  { key: "installed", label: t("agent.skills.installed"), cards: groups.value.installed },
  { key: "available", label: t("agent.skills.available"), cards: groups.value.available },
]);
const opened = computed(() => cards.value.find((c) => c.name === props.open && c.skill) ?? null);
// The card gets the focus back when the dialog closes: it may have changed group, so it is found by its name once drawn again.
watch(() => props.open, (now, was) => {
  if (was && !now) void nextTick(() => document.querySelector<HTMLElement>(`[data-skill="${CSS.escape(was)}"]`)?.focus());
});
const nothing = computed(() => filtering.value && !sections.value.some((g) => g.cards.length));
</script>

<template>
  <div class="agent-skills" data-test="agent-skills">
    <BaseNotice v-if="error && !open" tone="bad" icon="i-lucide-circle-alert" data-test="agent-skills-error">{{ error }}</BaseNotice>
    <BaseNotice tone="info" icon="i-lucide-info">
      {{ t("agent.skills.info") }}
      <i18n-t keypath="agent.skills.manage" tag="span"><template #link><NuxtLink to="/library" class="agent-skill-name" data-test="agent-skills-page">{{ t("agent.libraryPage.title") }}</NuxtLink></template></i18n-t>
    </BaseNotice>
    <div v-if="cards.length" class="skills-toolbar">
      <BaseSearch v-model="text" :label="t('agent.skills.search')" :placeholder="t('agent.skills.search')" data-test="agent-skills-search" />
      <select v-if="options.length > 5" v-model="source" class="select agent-skills__source" :aria-label="t('agent.skills.sourceLabel')" data-test="agent-skills-source">
        <option v-for="o in options" :key="o.id" :value="o.id">{{ o.label }} · {{ o.tag }}</option>
      </select>
      <BaseSegmented v-else v-model="source" :options="options" :label="t('agent.skills.sourceLabel')" data-test="agent-skills-source" />
    </div>
    <BaseEmpty v-if="nothing" data-test="agent-skills-none">
      {{ t("agent.skills.noMatch") }} <UButton size="xs" color="neutral" variant="outline" :label="t('agent.skills.clear')" data-test="agent-skills-clear" @click="clear" />
    </BaseEmpty>
    <template v-else>
    <section v-for="g in sections" :key="g.key">
      <h3 class="agent-costs__head" :data-test="`agent-skills-${g.key}-head`">{{ g.label }} <span class="num">{{ g.cards.length }}</span></h3>
      <div v-if="g.cards.length" class="agent-skill-grid" :data-test="`agent-skills-${g.key}`">
        <AgentSkillCard v-for="c in g.cards" :key="c.name" :name="c.name" :skill="c.skill" :folder="c.folder"
                        :tone="c.problem === 'gone' ? 'bad' : c.problem === 'called' ? 'warn' : undefined" @open="$emit('explore', c.name)">
          <template #meta>
            <span v-if="c.problem === 'gone'" class="agent-error" data-test="agent-skill-problem">{{ t("agent.skills.gone") }}</span>
            <span v-if="c.problem === 'called'" :title="t('agent.skills.called')" data-test="agent-skill-problem"><span aria-hidden="true">⚠</span><span class="sr-only">{{ t("agent.skills.called") }}</span></span>
            <span v-if="c.use && skillUncallable(c.use, tongue)" class="agent-error" data-test="agent-skill-uncallable">{{ skillUncallable(c.use, tongue) }}</span>
            <UButton v-if="c.use?.uncallable === 'human_only' && c.skill?.state === 'pulled'" size="xs" color="neutral" variant="outline" :label="t('agent.skills.unlock')"
                     :aria-label="t('agent.skills.unlockName', { name: c.name })" :disabled="busy" data-test="agent-skill-unlock" @click.stop="$emit('unlock', c.name)" />
            <span v-if="c.use" data-test="agent-skill-use">{{ skillUse(c.use, zone, tongue) }}</span>
          </template>
          <template #act>
            <AgentSkillAct :card="c" :busy="busy" @install="$emit('install', $event)" @uninstall="$emit('uninstall', $event)" />
          </template>
        </AgentSkillCard>
      </div>
      <BaseEmpty v-else-if="filtering" :data-test="`agent-skills-${g.key}-none`">{{ t("agent.skills.noMatch") }}</BaseEmpty>
      <BaseEmpty v-else-if="g.key === 'installed'">{{ t("agent.skills.noneInstalled") }}</BaseEmpty>
      <BaseEmpty v-else-if="!catalogue.length && !usage.length">{{ t("agent.skills.noneInCatalogue") }}</BaseEmpty>
      <BaseEmpty v-else>{{ t("agent.skills.allInstalled") }}</BaseEmpty>
    </section>
    </template>
    <AgentSkillScreen v-if="opened?.skill" :open="true" :skill="opened.skill" :detail="detail" :read-error="readError" :error="error"
                      @update:open="(v: boolean) => { if (!v) $emit('explore', ''); }" @retry="$emit('explore', opened.name)">
      <template #meta>
        <span v-if="opened.problem === 'gone'" class="agent-error">{{ t("agent.skills.gone") }}</span>
        <span v-if="opened.problem === 'called'">⚠ {{ t("agent.skills.calledFull", { n: opened.use?.calls ?? 0 }) }}</span>
        <span v-if="opened.use">{{ skillUse(opened.use, zone, tongue) }}</span>
      </template>
      <template #act><AgentSkillAct :card="opened" large :busy="busy" @install="$emit('install', $event)" @uninstall="$emit('uninstall', $event)" /></template>
    </AgentSkillScreen>
  </div>
</template>
