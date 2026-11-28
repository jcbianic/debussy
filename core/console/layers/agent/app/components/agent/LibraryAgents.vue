<script setup lang="ts">
// The instance's catalogue of agents (ADR 0088): each template a source offers, with its state, its source and, once pulled, a link to the agent's
// page. A source that moved since is a pill, nothing to choose (the agent is the instance's alone, ADR 0088 D4). One offered is seen first, on the
// screen of trust, then pulled: « Voir et tirer » only asks the page to open it. Presenter: the page acts (useLibrary).
import type { TemplateView } from "../../utils/library";

const props = defineProps<{ templates: TemplateView[]; busy?: boolean }>();
defineEmits<{ open: [word: string, source: string]; source: [source: string] }>();
const { t } = useI18n();
const shown = computed(() => agentsOffered(props.templates));
</script>

<template>
  <section class="skills-section" data-test="library-agents">
    <ul v-if="shown.length" class="skills-list" role="list">
      <li v-for="a in shown" :key="`${a.source}/${a.id}`" class="skills-row" data-test="library-agent">
        <div class="skills-row__main">
          <NuxtLink v-if="a.agent" :to="agentPath(a.agent)" class="agent-skill-name" data-test="library-agent-link">{{ a.id }}</NuxtLink>
          <b v-else class="mono">{{ a.id }}</b>
          <span class="skills-row__meta">
            <BasePill :tone="a.state === 'pulled' ? 'ok' : 'neutral'">{{ a.state === "pulled" ? t("agent.libraryAgents.pulled") : t("agent.libraryAgents.offered") }}</BasePill>
            <BasePill v-if="a.update" tone="warn" outline data-test="library-agent-update">{{ t("agent.libraryAgents.moved") }}</BasePill>
            <BaseLibraryBy v-if="a.source" :source="a.source" @source="$emit('source', $event)" />
          </span>
        </div>
        <UButton v-if="a.state === 'to_pull'" size="xs" icon="i-lucide-shield-check" :label="t('agent.libraryAgents.open')" :disabled="busy" data-test="library-agent-open" @click="$emit('open', a.id, a.source)" />
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("agent.libraryAgents.none") }}</BaseEmpty>
  </section>
</template>
