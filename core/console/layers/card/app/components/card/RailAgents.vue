<script setup lang="ts">
// The brick orders the agents (the handler first). A click on the handler opens the Exchange in the reading; a click on another, or on « Converser », opens a box to talk to it with the card in its context (ADR 0050). It draws and asks; the page acts.
import type { CardAgent } from "../../utils/cardRail";

const { t } = useI18n();
const props = defineProps<{ agents: readonly CardAgent[]; handler?: string; awaits?: boolean; other?: string; busy: boolean; failure: string; told: string; card?: number }>();
const emit = defineEmits<{ talk: [say: { agent: string; text: string; files?: File[] }]; open: [tab: string] }>();
const SHOWN = 3;
const chosen = ref("");
const unfolded = ref(new Set<string>());
const everything = ref(new Set<string>());
const toggled = (set: Set<string>, id: string) => { const next = new Set(set); if (!next.delete(id)) next.add(id); return next; };
const unfold = (id: string) => { unfolded.value = toggled(unfolded.value, id); };
const older = (id: string) => { everything.value = toggled(everything.value, id); };
const listed = (a: CardAgent) => (everything.value.has(a.id) ? a.sessions : a.sessions.slice(0, SHOWN));
const text = ref("");
const files = ref<File[]>([]);
const agent = computed(() => props.agents.find((a) => a.id === chosen.value) ?? null);
const persona = (a: CardAgent) => ({ id: a.id, name: a.name, has_face: a.has_face });
const talkTo = (a: CardAgent) => (a.title ? t("card.agents.talkToRole", { name: a.name, role: a.title }) : t("card.agents.talkTo", { name: a.name }));
function talk(id: string) { chosen.value = id; }
function pick(id: string) {
  if (id && id === props.handler) { emit("open", CARD_TALK_TAB); return; }
  chosen.value = chosen.value === id ? "" : id;
}
function send() { if (agent.value && (text.value.trim() || files.value.length)) emit("talk", { agent: agent.value.id, text: text.value.trim(), ...(files.value.length ? { files: files.value } : {}) }); }
watch(() => props.busy, (now, was) => { if (was && !now && !props.failure) text.value = ""; files.value = []; });
</script>

<template>
  <div v-if="agents.length" class="rail-agents" data-test="rail-agents">
    <div v-for="a in agents" :key="a.id" class="rail-agent-row">
      <button type="button" class="rail-agent" :aria-pressed="chosen === a.id" :title="talkTo(a)" :data-test="`rail-agent-${a.id}`" @click="pick(a.id)">
        <BasePersonaFace :persona="persona(a)" />
        <b>{{ a.name }}</b>
        <BaseRole :title="a.title" :description="a.description" />
        <small>{{ t("card.agents.interventions", { n: a.interventions }) }}</small>
        <BasePill v-if="awaits && a.id === handler" :tone="other ? undefined : 'warn'" data-test="rail-agent-awaits">{{ other ? t("card.bar.awaitsOther", { name: other }) : t("card.agents.awaitsYou") }}</BasePill>
        <SessionStatus v-if="a.sessions[0]" :status="a.sessions[0].status" />
      </button>
      <button type="button" class="rail-agent-toggle" :aria-expanded="unfolded.has(a.id)" :aria-label="t('card.rail.sessionsOf', { name: a.name })" :data-test="`sessions-toggle-${a.id}`" @click="unfold(a.id)">{{ unfolded.has(a.id) ? "▾" : "▸" }} {{ a.sessions.length }}</button>
      <BaseTalkButton :name="a.name" @talk="talk(a.id)" />
      <ul v-if="unfolded.has(a.id)" class="rail-agent-sessions" :data-test="`sessions-of-${a.id}`">
        <li v-for="s in listed(a)" :key="s.id"><SessionLink :session="s" /><SessionStatus :status="s.status" /></li>
        <li v-if="a.sessions.length > SHOWN">
          <button type="button" class="rail-agent-toggle" :data-test="`sessions-older-${a.id}`" @click="older(a.id)">{{ everything.has(a.id) ? t("card.rail.fold") : t("card.rail.olderSessions", { n: a.sessions.length - SHOWN }) }}</button>
        </li>
      </ul>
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
