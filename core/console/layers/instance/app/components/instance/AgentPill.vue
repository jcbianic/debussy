<script setup lang="ts">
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
