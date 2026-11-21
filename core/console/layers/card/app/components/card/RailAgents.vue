<script setup lang="ts">
// The agents that intervened on a card, a face each with its role, its status and how many of its sessions worked there. A click on it,
// or on « Converser » beside it (BaseTalkButton, the same action as everywhere an agent is shown), opens a box to talk to it with the card in its context (the Director's conversation with that agent, ADR 0050); once begun, the
// conversation is read on the agent's page. It draws and asks; the page acts.
import type { CardAgent } from "../../utils/cards";

const props = defineProps<{ agents: readonly CardAgent[]; busy: boolean; failure: string; told: string; card?: number }>();
const emit = defineEmits<{ talk: [say: { agent: string; text: string; files?: File[] }] }>();
const SHOWN = 3;   // sessions shown before the older ones fold
const chosen = ref("");
const unfolded = ref(new Set<string>());   // the agents whose sessions are listed
const everything = ref(new Set<string>());   // those whose older sessions are listed too
const toggled = (set: Set<string>, id: string) => { const next = new Set(set); if (!next.delete(id)) next.add(id); return next; };
const unfold = (id: string) => { unfolded.value = toggled(unfolded.value, id); };
const older = (id: string) => { everything.value = toggled(everything.value, id); };
const listed = (a: CardAgent) => (everything.value.has(a.id) ? a.sessions : a.sessions.slice(0, SHOWN));
const text = ref("");
const files = ref<File[]>([]);
const agent = computed(() => props.agents.find((a) => a.id === chosen.value) ?? null);
const persona = (a: CardAgent) => ({ id: a.id, name: a.name, has_face: a.has_face });
function talk(id: string) { chosen.value = id; }
function pick(id: string) { chosen.value = chosen.value === id ? "" : id; }
function send() { if (agent.value && (text.value.trim() || files.value.length)) emit("talk", { agent: agent.value.id, text: text.value.trim(), ...(files.value.length ? { files: files.value } : {}) }); }
watch(() => props.busy, (now, was) => { if (was && !now && !props.failure) text.value = ""; files.value = []; });   // sent: empty again; refused: kept
</script>

<template>
  <div v-if="agents.length" class="rail-agents" data-test="rail-agents">
    <div v-for="a in agents" :key="a.id" class="rail-agent-row">
      <button type="button" class="rail-agent" :aria-pressed="chosen === a.id" :title="`Parler à ${a.name} de cette carte`" :data-test="`rail-agent-${a.id}`" @click="pick(a.id)">
        <BasePersonaFace :persona="persona(a)" />
        <b>{{ a.name }}</b>
        <small>{{ a.interventions }} {{ a.interventions > 1 ? "interventions" : "intervention" }}</small>
        <BasePill>{{ a.status }}</BasePill>
      </button>
      <button type="button" class="rail-agent-toggle" :aria-expanded="unfolded.has(a.id)" :aria-label="`Sessions de ${a.name}`" :data-test="`sessions-toggle-${a.id}`" @click="unfold(a.id)">{{ unfolded.has(a.id) ? "▾" : "▸" }} {{ a.sessions.length }}</button>
      <BaseTalkButton :name="a.name" @talk="talk(a.id)" />
      <ul v-if="unfolded.has(a.id)" class="rail-agent-sessions" :data-test="`sessions-of-${a.id}`">
        <li v-for="s in listed(a)" :key="s.id"><SessionLink :session="s" /><BasePill>{{ s.status }}</BasePill></li>
        <li v-if="a.sessions.length > SHOWN">
          <button type="button" class="rail-agent-toggle" :data-test="`sessions-older-${a.id}`" @click="older(a.id)">{{ everything.has(a.id) ? "replier" : `+ ${a.sessions.length - SHOWN} plus anciennes` }}</button>
        </li>
      </ul>
    </div>
  </div>
  <p v-else class="rail-note" data-test="rail-no-agent">Aucun agent n'est encore intervenu sur cette carte.</p>
  <div v-if="agent" class="rail-talk" data-test="rail-talk">
    <p class="rail-note">Conversation avec <b>{{ agent.name }}</b>, la carte en contexte : son adresse lui est donnée, il la lit.</p>
    <BaseComposer v-model="text" v-model:files="files" surface="card-agent" :about="card ? `card:${card}` : ''" label="Démarrer" :busy="busy" :placeholder="`Parler à ${agent.name} de cette carte…`" :aria-label="`Message à ${agent.name}`" data-test="rail-talk-text" @submit="send" />
    <div v-if="told === agent.id" class="rail-talk__foot">
      <NuxtLink :to="agentPath(agent.id)" data-test="rail-talk-open">Ouvrir la conversation →</NuxtLink>
    </div>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="rail-talk-failure">{{ failure }}</BaseNotice>
  </div>
</template>
