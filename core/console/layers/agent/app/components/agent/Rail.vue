<script setup lang="ts">
// An agent's rail: who it presents itself as (its face, its name, its short title, its personality), what it may do (who declares it, its skills, the tools it has, those it never has), its function with the posts it holds, each where it is, with its share
// of their assignments. Its department sits with its persona, leading to the departments (ADR 0071). `face`: where its image is served, null when its persona of the day names none (or it does not load): its initial is drawn then, as the badge does.
import type { AgentDetail, AgentPost, AgentView, PersonaView } from "../../utils/assignments";
import type { FieldState, SettingsField } from "../../composables/useAgentSettings.ts";
import type { AgentSettings as SettingsView } from "../../utils/agentSettings.ts";
import { tk, type MessageKey } from "../../../../../app/utils/i18n.ts";

type SettingsFields = Partial<Record<SettingsField, FieldState>>;
const props = defineProps<{ agent: AgentView; face: string | null; posts: AgentPost[]; busy?: boolean; error?: string; personas?: PersonaView[]; faces?: string[]; personaBusy?: boolean; personaError?: string; settings: SettingsView; settingsBusy?: boolean; settingsFailure?: string; harnesses?: AgentDetail["harnesses"]; settingsRefused?: string; settingsDropped?: { key: string; value: string }[]; settingsTrack?: { fields: SettingsFields; publication: string } }>();
const emit = defineEmits<{
  copy: [id: string]; save: [title: string, description: string];
  edit: [change: { harness?: string; model?: string; effort?: string }];
  cast: [word: string]; write: [word: string, name: string, face: string, personality: string, to: string]; drop: [word: string];
}>();
// Who plays the agent is chosen here (ADR 0096): `choosing` opens the choice (the address' `?persona=pick` does), `editing a persona` the form.
const choosing = defineModel<boolean>("choosing", { default: false });
const form = ref<{ word: string } | null>(null);
const formPersona = computed(() => (form.value?.word ? (props.personas ?? []).find((p) => p.word === form.value!.word) ?? null : null));
const write = (...args: [string, string, string, string, string]) => { emit("write", ...args); form.value = null; };
// The role and its description are written in place: `editing` is the page's to close once the file is written (it stays open on a refusal).
const editing = defineModel<boolean>("editing", { default: false });
const title = ref("");
const description = ref("");
watch(editing, (on) => { if (on) { title.value = props.agent.title ?? ""; description.value = props.agent.description ?? ""; } });
const broken = ref(false);
const { t } = useI18n();
const BY: Record<string, MessageKey> = { core: tk("agent.rail.core"), instance: tk("agent.rail.instance") };
const label = useLabel();
const connectors = computed(() => {
  const { mcp, mcp_problem: problem } = props.agent;
  if (mcp == null) return t("agent.rail.account");
  const names = mcp.join(", ") || t("agent.rail.none");
  return problem ? t("agent.rail.mcpProblem", { names, why: problem }) : names;
});
const hooks = computed(() => {
  const { hooks: named = [], hooks_problem: problem, hooks_unheld: unheld } = props.agent;
  if (!named.length) return [];
  const names = named.map((h) => h.name).join(", ");
  return [{ label: t("agent.rail.hooks"), value: problem ? t("agent.rail.hooksProblem", { names, why: problem }) : unheld ? t("agent.rail.hooksUnheld", { names }) : names, mono: true }];
});
const facts = computed(() => [
  { label: t("agent.rail.declaredBy"), value: props.agent.declared_by.map((w) => (BY[w] ? label(BY[w]) : w)).join(" + ") || t("agent.rail.nobody") },
  { label: t("agent.rail.skills"), value: props.agent.skills.map((n) => (props.agent.skills_missing?.includes(n) ? t("agent.rail.skillMissing", { name: n }) : n)).join(", ") },
  { label: t("agent.rail.connectors"), value: connectors.value, mono: true },
  ...hooks.value,
  { label: t("agent.rail.tools"), value: props.agent.allowed_tools.join(", ") || t("agent.rail.all"), mono: true },
  { label: t("agent.rail.never"), value: props.agent.disallowed_tools.join(", ") || t("agent.rail.none"), mono: true },
]);
const held = computed(() => props.posts.map((p) => ({ label: p.post, value: p.scope_name })));
</script>

<template>
  <BaseFold name="agent-rail-persona" :title="$t('agent.rail.persona')" icon="i-lucide-user-round">
    <div class="agent-persona" data-test="agent-persona">
      <img v-if="face && !broken" class="agent-face" :src="face" :alt="$t('agent.rail.faceOf', { name: agent.shown })" data-test="agent-face" @error="broken = true">
      <span v-else class="agent-face agent-face-initial" aria-hidden="true" data-test="agent-initial">{{ agent.shown.charAt(0).toUpperCase() }}</span>
      <template v-if="agent.name || agent.personality">
        <b v-if="agent.name">{{ agent.shown }}</b>
        <p v-if="agent.personality">{{ agent.personality }}</p>
      </template>
      <BaseEmpty v-else-if="!agent.title">{{ $t('agent.rail.noPersona') }}</BaseEmpty>
      <template v-if="personas">
        <UButton v-if="!choosing" size="xs" color="neutral" variant="ghost" icon="i-lucide-users-round" :label="$t('agent.persona.change')" data-test="persona-change" @click="choosing = true" />
        <template v-else>
          <AgentPersonaForm v-if="form" :persona="formPersona" :faces="faces ?? []" :busy="personaBusy" :error="personaError" @save="write" @drop="(w) => { emit('drop', w); form = null; }" @cancel="form = null" />
          <AgentPersonaPick v-else :agent="agent.id" :personas="personas" :current="agent.persona" :busy="personaBusy" :error="personaError"
                            @cast="(w) => emit('cast', w)" @create="form = { word: '' }" @edit="(w) => form = { word: w }" />
          <UButton v-if="!form" size="xs" color="neutral" variant="ghost" :label="$t('agent.persona.cancel')" data-test="persona-close" @click="choosing = false" />
        </template>
      </template>
      <form v-if="editing" class="agent-role-edit" data-test="agent-role-edit" @submit.prevent="emit('save', title, description)">
        <UInput v-model="title" :maxlength="60" :placeholder="$t('agent.rail.rolePlaceholder')" :aria-label="$t('agent.rail.role')" data-test="agent-role-title" />
        <UTextarea v-model="description" data-editor :maxlength="280" :rows="3" :placeholder="$t('agent.rail.descriptionPlaceholder')" :aria-label="$t('agent.rail.roleDescription')" data-test="agent-role-description" />
        <BaseNotice v-if="error" tone="bad" data-test="agent-role-error">{{ error }}</BaseNotice>
        <span class="agent-role-edit__acts">
          <UButton type="submit" size="sm" :loading="busy" :label="$t('agent.rail.save')" data-test="agent-role-save" />
          <UButton type="button" size="sm" color="neutral" variant="ghost" :disabled="busy" :label="$t('agent.rail.cancel')" data-test="agent-role-cancel" @click="editing = false" />
        </span>
      </form>
      <template v-else>
        <p v-if="agent.title" data-test="agent-title">{{ agent.title }}</p>
        <p v-if="agent.description" data-test="agent-description">{{ agent.description }}</p>
        <UButton v-if="agent.title" size="xs" color="neutral" variant="ghost" icon="i-lucide-pen-line" :label="$t('agent.rail.editRole')" data-test="agent-role-edit-open" @click="editing = true" />
        <UButton v-else size="xs" color="neutral" variant="ghost" icon="i-lucide-plus" :label="$t('agent.rail.addRole')" data-test="agent-role-add" @click="editing = true" />
      </template>
      <p data-test="agent-id">{{ $t('agent.rail.id') }} · <BaseCopyId :id="agent.id" @copy="(id) => $emit('copy', id)" /></p>
      <p v-if="agent.department" data-test="agent-department">{{ $t('agent.rail.department') }} · <NuxtLink :to="`${organisationPath()}?view=departments`" class="agent-link">{{ agent.department }}</NuxtLink></p>
    </div>
  </BaseFold>
  <AgentSettings :agent="agent" :settings="settings" :busy="settingsBusy" :failure="settingsFailure" :harnesses="harnesses" :refused="settingsRefused" :dropped="settingsDropped" :fields="settingsTrack?.fields" :publication="settingsTrack?.publication" @edit="(change) => $emit('edit', change)" />
  <BaseFold name="agent-rail-permissions" :title="$t('agent.rail.permissions')" icon="i-lucide-shield">
    <BaseFacts :facts="facts" data-test="agent-permissions" />
  </BaseFold>
  <BaseFold name="agent-rail-posts" :title="$t('agent.rail.posts')" icon="i-lucide-network">
    <div data-test="agent-posts">
      <BaseFacts :facts="held" />
      <p v-for="p in posts.filter((x) => x.requests)" :key="`${p.scope} ${p.post}`"><NuxtLink :to="boardPath(p.requests)" class="agent-link" data-test="agent-post-requests">{{ $t('agent.rail.requests', { post: p.post, scope: p.scope_name }) }}</NuxtLink></p>
      <BaseEmpty v-if="!posts.length">{{ $t('agent.rail.noPost') }}</BaseEmpty>
    </div>
  </BaseFold>
</template>
