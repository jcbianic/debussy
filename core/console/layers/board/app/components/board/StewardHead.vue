<script setup lang="ts">
import type { Persona } from "~/utils/persona";

defineProps<{ head: ReturnType<typeof sessionTalkHead>; persona: Persona | null; sessionTo: string; busy: boolean; retitleFailure: string }>();
defineEmits<{ retitle: [title: string]; dismiss: [] }>();
const { t } = useI18n();
</script>

<template>
  <SessionTalkHead :head="head" :persona="persona" :agent-to="persona ? agentPath(persona.id) : ''" :session-to="sessionTo" :busy="busy" :retitle-failure="retitleFailure" @retitle="$emit('retitle', $event)" @dismiss="$emit('dismiss')">
    <template #mark><UIcon name="i-lucide-crown" class="icon-s talk-head__crown" /></template>
    <template v-if="sessionTo" #session>
      <UButton :to="sessionTo" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('board.steward.session')" data-test="board-steward-page" />
    </template>
  </SessionTalkHead>
</template>
