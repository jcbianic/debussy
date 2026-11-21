<script setup lang="ts">
// The agents that intervened on a card, a face each with its role, its status and how many of its sessions worked there. A click on it,
// or on « Converser » beside it (BaseTalkButton, the same action as everywhere an agent is shown), opens a box to talk to it with the card in its context (the Director's conversation with that agent, ADR 0050); once begun, the
// conversation is read on the agent's page. It draws and asks; the page acts.
import type { CardAgent } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ agents: readonly CardAgent[]; busy: boolean; failure: string; told: string; card?: number }>();
const emit = defineEmits<{ talk: [say: { agent: string; text: string; files?: File[] }] }>();
const chosen = ref("");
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
      <button type="button" class="rail-agent" :aria-pressed="chosen === a.id" :title="t('card.agents.talkTo', { name: a.name })" :data-test="`rail-agent-${a.id}`" @click="pick(a.id)">
        <BasePersonaFace :persona="persona(a)" />
        <b>{{ a.name }}</b>
        <small>{{ a.id }} · {{ t("card.agents.interventions", { n: a.interventions }) }}</small>
        <BasePill>{{ a.status }}</BasePill>
      </button>
      <BaseTalkButton :name="a.name" @talk="talk(a.id)" />
    </div>
  </div>
  <p v-else class="rail-note" data-test="rail-no-agent">{{ t("card.agents.none") }}</p>
  <div v-if="agent" class="rail-talk" data-test="rail-talk">
    <i18n-t keypath="card.agents.conversation" tag="p" class="rail-note"><template #name><b>{{ agent.name }}</b></template></i18n-t>
    <BaseComposer v-model="text" v-model:files="files" surface="card-agent" :about="card ? `card:${card}` : ''" :label="t('card.agents.start')" :busy="busy" :placeholder="t('card.agents.placeholder', { name: agent.name })" :aria-label="t('card.agents.message', { name: agent.name })" data-test="rail-talk-text" @submit="send" />
    <div v-if="told === agent.id" class="rail-talk__foot">
      <NuxtLink :to="agentPath(agent.id)" data-test="rail-talk-open">{{ t("card.agents.open") }}</NuxtLink>
    </div>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="rail-talk-failure">{{ failure }}</BaseNotice>
  </div>
</template>
