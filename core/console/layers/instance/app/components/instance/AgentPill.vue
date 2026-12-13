<script setup lang="ts">
// The pill of the agent that manages the instance's extensions (the instance steward), on the Extensions page and in its conversation:
// its face and its name (Debussy, Clara…), then its post. Before a first subject has made it born, no persona is known: its crown and
// its post's name. A presenter.
import type { Persona } from "~/utils/persona";

defineProps<{ persona: Persona | null; post: string }>();
const { t } = useI18n();
</script>

<template>
  <span class="instance-agent" data-test="agent-pill" :title="t('instance.agent.title', { post })">
    <BasePersonaFace v-if="persona" :persona="persona" size="s" />
    <UIcon v-else name="i-lucide-crown" class="icon-s instance-steward__crown" />
    <b data-test="agent-name">{{ persona ? personaName(persona) : post }}</b>
    <BaseRole v-if="persona" :title="persona.title" :description="persona.description" />
    <small v-if="persona" class="instance-agent__post" data-test="agent-post">{{ post }}</small>
  </span>
</template>
