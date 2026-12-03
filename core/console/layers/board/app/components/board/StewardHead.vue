<script setup lang="ts">
// The head of the steward's panel: the steward's face with its crown, its conversation's head (`SessionTalkHead`) and the link to its session, when there is one (`sessionTo`).
// In evolution mode (`card`: the request's number), a bar under it leads back to the conversations and to the request's card. Presenter: the panel gives the head, the persona and what renaming says; the conversation's region renames.
import type { Persona } from "~/utils/persona";

defineProps<{ head: ReturnType<typeof sessionTalkHead>; persona: Persona | null; sessionTo: string; busy: boolean; retitleFailure: string; card?: number }>();
defineEmits<{ retitle: [title: string]; dismiss: []; leave: [] }>();
const { t } = useI18n();
</script>

<template>
  <SessionTalkHead :head="head" :persona="persona" :agent-to="persona ? agentPath(persona.id) : ''" :session-to="sessionTo" :busy="busy" :retitle-failure="retitleFailure" @retitle="$emit('retitle', $event)" @dismiss="$emit('dismiss')">
    <template #mark><UIcon name="i-lucide-crown" class="icon-s talk-head__crown" /></template>
    <template v-if="sessionTo" #session>
      <UButton :to="sessionTo" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('board.steward.session')" data-test="board-steward-page" />
    </template>
  </SessionTalkHead>
  <div v-if="card" class="board-evolution__bar board-evolution__bar--head" data-test="evolution-bar">
    <UButton size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-left" :label="t('board.evolutions.back')" data-test="evolution-back" @click="$emit('leave')" />
    <UButton :to="cardPath({ id: card })" size="sm" color="primary" variant="outline" icon="i-lucide-kanban" :label="t('board.evolutions.card', { n: card })" :title="t('board.evolutions.cardTitle', { n: card })" data-test="evolution-card-link" />
  </div>
</template>
