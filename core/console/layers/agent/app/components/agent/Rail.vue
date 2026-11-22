<script setup lang="ts">
// An agent's rail: who it presents itself as (its face, its name, its short title, its personality), what it may do (who declares it, its model and
// effort, its skills, the tools it has, those it never has), its function with the posts it holds, each where it is, with its share
// of their assignments. Its department sits with its persona, leading to the departments (ADR 0071). `face`: where its image is served, null when it names none; an image that does not load is not drawn.
import type { AgentPost, AgentView } from "../../utils/assignments";
import { tk, type MessageKey } from "../../../../../app/utils/i18n.ts";

const props = defineProps<{ agent: AgentView; face: string | null; posts: AgentPost[] }>();
defineEmits<{ copy: [id: string] }>();
const broken = ref(false);
const { t } = useI18n();
const BY: Record<string, MessageKey> = { core: tk("agent.rail.core"), instance: tk("agent.rail.instance") };
const label = useLabel();
const facts = computed(() => [
  { label: t("agent.rail.declaredBy"), value: props.agent.declared_by.map((w) => (BY[w] ? label(BY[w]) : w)).join(" + ") || t("agent.rail.nobody") },
  { label: t("agent.rail.model"), value: props.agent.model }, { label: t("agent.rail.effort"), value: props.agent.effort },
  { label: t("agent.rail.skills"), value: props.agent.skills.join(", ") },
  { label: t("agent.rail.tools"), value: props.agent.allowed_tools.join(", ") || t("agent.rail.all"), mono: true },
  { label: t("agent.rail.never"), value: props.agent.disallowed_tools.join(", ") || t("agent.rail.none"), mono: true },
]);
const held = computed(() => props.posts.map((p) => ({ label: p.post, value: t("agent.rail.heldPost", { scope: p.scope_name, weight: p.weight, share: p.share }) })));
</script>

<template>
  <BaseFold name="agent-rail-persona" :title="$t('agent.rail.persona')" icon="i-lucide-user-round">
    <div class="agent-persona" data-test="agent-persona">
      <img v-if="face && !broken" class="agent-face" :src="face" :alt="$t('agent.rail.faceOf', { name: agent.shown })" data-test="agent-face" @error="broken = true">
      <template v-if="agent.name || agent.personality || agent.title">
        <b v-if="agent.name">{{ agent.shown }}</b>
        <p v-if="agent.title" data-test="agent-title">{{ agent.title }}</p>
        <p v-if="agent.personality">{{ agent.personality }}</p>
      </template>
      <BaseEmpty v-else>{{ $t('agent.rail.noPersona') }}</BaseEmpty>
      <p data-test="agent-id">{{ $t('agent.rail.id') }} · <BaseCopyId :id="agent.id" @copy="(id) => $emit('copy', id)" /></p>
      <p v-if="agent.department" data-test="agent-department">{{ $t('agent.rail.department') }} · <NuxtLink :to="`${organisationPath()}?view=departments`" class="agent-link">{{ agent.department }}</NuxtLink></p>
    </div>
  </BaseFold>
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
