<script setup lang="ts">
// A card's rail: its facts (board, type, state, where it stands, who created it, when), a way to change its state (on a board, one of
// its states, those it refuses greyed out with their reason (BaseMoves); without a board, a word) and, on a board, its type (the board's other
// types, those it refuses from where the card is greyed out with their reason; a stray says so, its board's master puts it back), its orchestrator (spoken to in the talk tab of its page), its agents' sessions (each leads to its page), and archiving it (BaseArchive, in two steps; it is kept with its journal, but
// its state no longer changes), or, archived, unarchiving it (one step: it only brings it back).
import type { CardDetail, CardWrite } from "../../utils/cards";
import type { AskBody } from "../../../../../app/utils/ask";

const props = withDefaults(
  defineProps<{ detail: CardDetail; busy: boolean; failure: string; writing?: boolean; wrote?: string; asking?: boolean; askFailure?: string }>(),
  { writing: false, wrote: "", asking: false, askFailure: "" },
);
const line = defineModel<CardWrite>("line", { default: () => ({ kind: "", text: "" }) });
const emit = defineEmits<{ state: [to: string]; type: [to: string]; archive: []; unarchive: []; write: []; demand: [ask: AskBody] }>();
const lineText = computed({ get: () => line.value.text, set: (text: string) => { line.value = { ...line.value, text }; } });
function pickKind(e: Event) { line.value = { ...line.value, kind: (e.target as HTMLSelectElement).value }; }
const next = ref("");
const retype = ref("");
const ask = ref(emptyAsk());
const asked = computed(() => askBody(ask.value));
const askable = computed(() => !!card.value.board && !card.value.archived_at && !!props.detail.type?.artifacts.length);
function submitAsk() { if (asked.value) emit("demand", asked.value); }
watch(() => props.asking, (now, was) => { if (was && !now && !props.askFailure) ask.value = emptyAsk(); });   // done: empty again; refused: kept, to be corrected
const card = computed(() => props.detail.card);
const facts = computed(() => [
  { label: "Board", value: card.value.board },
  ...(card.value.board ? [{ label: "Type", value: props.detail.type?.label || card.value.type || "aucun" }] : []),
  { label: "État", value: card.value.state, mono: true },
  ...(card.value.board ? [{ label: "Issue", value: cardOutcomeText(props.detail.outcome) }] : []),
  { label: "Créée par", value: card.value.requester_name },
  { label: "Créée", value: shortTime(card.value.created_at) },
  { label: "Modifiée", value: shortTime(card.value.updated_at) },
  ...(card.value.archived_at ? [{ label: "Archivée", value: shortTime(card.value.archived_at) }] : []),
]);
function submit() { if (next.value.trim()) { emit("state", next.value.trim()); next.value = ""; } }
function submitType() { if (retype.value) { emit("type", retype.value); retype.value = ""; } }
</script>

<template>
  <BaseFold title="Carte" icon="i-lucide-square-kanban"><BaseFacts :facts="facts" data-test="card-facts" /></BaseFold>
  <BaseFold v-if="!card.archived_at" title="État" icon="i-lucide-milestone">
    <BaseMoves v-if="card.board" :moves="detail.moves" :busy="busy" data-test="card-move" @move="(to) => emit('state', to)" />
    <form v-else class="inline-form" @submit.prevent="submit">
      <UInput v-model="next" size="sm" placeholder="nouvel état" aria-label="Nouvel état" data-test="card-next-state" />
      <UButton type="submit" size="sm" color="neutral" variant="outline" label="Changer" :loading="busy" :disabled="!next.trim()" data-test="card-state-submit" />
    </form>
  </BaseFold>
  <BaseFold v-if="card.board && !card.archived_at && (detail.retypes.length || detail.stray)" title="Type" icon="i-lucide-shapes">
    <p v-if="detail.stray" class="rail-note" data-test="card-stray">Égarée : hors du chemin de son type. Le master du board la replace ; ou donnez-lui un état de son chemin.</p>
    <form v-if="detail.retypes.length" class="inline-form" @submit.prevent="submitType">
      <select v-model="retype" class="select" aria-label="Nouveau type" data-test="card-retype">
        <option value="">changer de type…</option>
        <option v-for="t in detail.retypes" :key="t.type" :value="t.type" :disabled="!!t.refused">{{ cardRetypeText(t) }}</option>
      </select>
      <UButton type="submit" size="sm" color="neutral" variant="outline" label="Changer" :loading="busy" :disabled="!retype" data-test="card-retype-submit" />
    </form>
  </BaseFold>
  <BaseFold v-if="card.board" title="Orchestrateur" icon="i-lucide-route">
    <p v-if="detail.orchestrator" class="card-orchestrator" data-test="card-orchestrator">
      <SessionLink :session="detail.orchestrator" />
      <BasePill>{{ detail.orchestrator.status }}</BasePill>
    </p>
    <p v-else class="rail-note">Pas d'orchestrateur : si son board en donne un, le premier message (onglet Échange) le démarre.</p>
  </BaseFold>
  <BaseFold v-if="askable || detail.demands.length" title="Demandes" icon="i-lucide-hand-helping" :count="detail.demands.length">
    <ul v-if="detail.demands.length" class="card-demands" data-test="card-demands">
      <li v-for="(d, i) in detail.demands" :key="i" :data-missing="d.missing || undefined">{{ cardDemandText(d) }}</li>
    </ul>
    <form v-if="askable" class="form-stack" @submit.prevent="submitAsk">
      <BaseAsk v-model:form="ask" :types="detail.type!.artifacts" :steps="detail.ask_steps" title="Demander des artefacts" />
      <UButton type="submit" size="sm" color="neutral" variant="outline" label="Demander" :loading="asking" :disabled="!asked" data-test="card-demand-submit" />
      <BaseNotice v-if="askFailure" tone="bad" icon="i-lucide-circle-alert" data-test="card-demand-failure">{{ askFailure }}</BaseNotice>
    </form>
  </BaseFold>
  <BaseFold v-if="detail.writable.length && !card.archived_at" title="Journal" icon="i-lucide-notebook-pen">
    <select v-if="detail.writable.length > 1" :value="line.kind || detail.writable[0]!.id" class="select" aria-label="Genre de la ligne" data-test="card-line-kind" @change="pickKind">
      <option v-for="k in detail.writable" :key="k.id" :value="k.id">{{ k.label }}</option>
    </select>
    <BaseComposer v-model="lineText" :busy="writing" :failure="wrote" :rows="3" :label="detail.writable.length > 1 ? 'Écrire au journal' : `Écrire : ${detail.writable[0]!.label}`"
      placeholder="Pour l'orchestrateur, et pour la suite" data-test="card-line" @submit="emit('write')" />
  </BaseFold>
  <BaseFold title="Sessions" icon="i-lucide-radar" :count="detail.sessions.length">
    <ul v-if="detail.sessions.length" class="card-sessions" data-test="card-sessions">
      <li v-for="s in detail.sessions" :key="s.id">
        <SessionLink :session="s" />
        <BasePill>{{ s.status }}</BasePill>
      </li>
    </ul>
    <p v-else class="rail-note">Aucune session : ses affectations n'en ont pas encore (owner <code>card:{{ card.id }}</code>).</p>
  </BaseFold>
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  <div v-if="card.archived_at" class="archive">
    <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-archive-restore" label="Désarchiver" :loading="busy" data-test="card-unarchive" @click="emit('unarchive')" />
  </div>
  <BaseArchive v-else :busy="busy" @archive="emit('archive')" />
</template>
