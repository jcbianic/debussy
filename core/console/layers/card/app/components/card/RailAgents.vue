<script setup lang="ts">
// The agents that intervened on a card, a face each with its role, its status and how many of its sessions worked there. A click on it,
// or on « Converser » beside it (BaseTalkButton, the same action as everywhere an agent is shown), opens a box to talk to it with the card in its context (the Director's conversation with that agent, ADR 0050); once begun, the
// conversation is read on the agent's page. It draws and asks; the page acts.
import type { CardAgent } from "../../utils/cards";

const props = defineProps<{ agents: readonly CardAgent[]; busy: boolean; failure: string; told: string }>();
const emit = defineEmits<{ talk: [say: { agent: string; text: string }] }>();
const chosen = ref("");
const text = ref("");
const agent = computed(() => props.agents.find((a) => a.id === chosen.value) ?? null);
const persona = (a: CardAgent) => ({ id: a.id, name: a.name, has_face: a.has_face, function: "", function_name: a.function_name });
function talk(id: string) { chosen.value = id; }
function pick(id: string) { chosen.value = chosen.value === id ? "" : id; }
function send() { if (agent.value && text.value.trim()) emit("talk", { agent: agent.value.id, text: text.value.trim() }); }
watch(() => props.busy, (now, was) => { if (was && !now && !props.failure) text.value = ""; });   // sent: empty again; refused: kept
</script>

<template>
  <div v-if="agents.length" class="rail-agents" data-test="rail-agents">
    <div v-for="a in agents" :key="a.id" class="rail-agent-row">
      <button type="button" class="rail-agent" :aria-pressed="chosen === a.id" :title="`Parler à ${a.name} de cette carte`" :data-test="`rail-agent-${a.id}`" @click="pick(a.id)">
        <BasePersonaFace :persona="persona(a)" />
        <b>{{ a.name }}</b>
        <small>{{ a.function_name || a.id }} · {{ a.interventions }} {{ a.interventions > 1 ? "interventions" : "intervention" }}</small>
        <BasePill>{{ a.status }}</BasePill>
      </button>
      <BaseTalkButton :name="a.name" @talk="talk(a.id)" />
    </div>
  </div>
  <p v-else class="rail-note" data-test="rail-no-agent">Aucun agent n'est encore intervenu sur cette carte.</p>
  <form v-if="agent" class="rail-talk" data-test="rail-talk" @submit.prevent="send">
    <p class="rail-note">Conversation avec <b>{{ agent.name }}</b>, la carte en contexte : son adresse lui est donnée, il la lit.</p>
    <UTextarea v-model="text" :rows="2" :placeholder="`Parler à ${agent.name} de cette carte…`" :aria-label="`Message à ${agent.name}`" data-test="rail-talk-text" />
    <div class="rail-talk__foot">
      <UButton type="submit" size="sm" color="neutral" variant="outline" label="Démarrer" :loading="busy" :disabled="!text.trim()" data-test="rail-talk-send" />
      <NuxtLink v-if="told === agent.id" :to="agentPath(agent.id)" data-test="rail-talk-open">Ouvrir la conversation →</NuxtLink>
    </div>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="rail-talk-failure">{{ failure }}</BaseNotice>
  </form>
</template>
