<script setup lang="ts">
// A card's rail: its facts (board, type, state, where it stands, who created it, when), a way to change its state (on a board, one of
// its states, those it refuses greyed out with their reason; without a board, a word) and, on a board, its type (the board's other
// types, those it refuses from where the card is greyed out with their reason), the sessions it owns (each leads to its page), and archiving it (in two
// steps; it is kept with its journal, but its state no longer changes).
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ detail: CardDetail; busy: boolean; failure: string }>();
const emit = defineEmits<{ state: [to: string]; type: [to: string]; archive: [] }>();
const next = ref("");
const retype = ref("");
const confirming = ref(false);
const card = computed(() => props.detail.card);
const facts = computed(() => [
  { label: "Board", value: card.value.board },
  ...(card.value.board ? [{ label: "Type", value: card.value.type || "sans type", mono: true }] : []),
  { label: "État", value: card.value.state, mono: true },
  ...(card.value.board ? [{ label: "Issue", value: cardOutcomeText(props.detail.outcome) }] : []),
  { label: "Créée par", value: card.value.requester },
  { label: "Créée", value: shortTime(card.value.created_at) },
  { label: "Modifiée", value: shortTime(card.value.updated_at) },
  ...(card.value.archived_at ? [{ label: "Archivée", value: shortTime(card.value.archived_at) }] : []),
]);
function submit() { if (next.value.trim()) { emit("state", next.value.trim()); next.value = ""; } }
function submitType() { if (retype.value) { emit("type", retype.value); retype.value = ""; } }
</script>

<template>
  <BaseFold title="Carte"><BaseFacts :facts="facts" data-test="card-facts" /></BaseFold>
  <BaseFold v-if="!card.archived_at" title="État">
    <form class="card-state-form" @submit.prevent="submit">
      <select v-if="card.board" v-model="next" class="card-move" aria-label="Nouvel état" data-test="card-move">
        <option value="">déplacer vers…</option>
        <option v-for="m in detail.moves" :key="m.state" :value="m.state" :disabled="!!m.refused">{{ cardMoveText(m) }}</option>
      </select>
      <UInput v-else v-model="next" size="sm" placeholder="nouvel état" aria-label="Nouvel état" data-test="card-next-state" />
      <UButton type="submit" size="sm" color="neutral" variant="outline" label="Changer" :loading="busy" :disabled="!next.trim()" data-test="card-state-submit" />
    </form>
  </BaseFold>
  <BaseFold v-if="card.board && !card.archived_at && detail.retypes.length" title="Type">
    <form class="card-state-form" @submit.prevent="submitType">
      <select v-model="retype" class="card-move" aria-label="Nouveau type" data-test="card-retype">
        <option value="">changer de type…</option>
        <option v-for="t in detail.retypes" :key="t.type" :value="t.type" :disabled="!!t.refused">{{ cardRetypeText(t) }}</option>
      </select>
      <UButton type="submit" size="sm" color="neutral" variant="outline" label="Changer" :loading="busy" :disabled="!retype" data-test="card-retype-submit" />
    </form>
  </BaseFold>
  <BaseFold title="Sessions" :count="detail.sessions.length">
    <ul v-if="detail.sessions.length" class="card-sessions" data-test="card-sessions">
      <li v-for="s in detail.sessions" :key="s.id">
        <NuxtLink :to="`/sessions/${encodeURIComponent(s.name)}`" class="card-link">{{ s.name }}</NuxtLink>
        <BasePill>{{ s.status }}</BasePill>
        <small v-if="s.archived">archivée</small>
      </li>
    </ul>
    <p v-else class="card-none">Aucune session ne lui appartient (owner <code>card:{{ card.id }}</code>).</p>
  </BaseFold>
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  <div v-if="!card.archived_at" class="card-archive">
    <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-archive" label="Archiver" data-test="card-archive" @click="confirming = true" />
    <template v-else>
      <UButton size="sm" color="neutral" icon="i-lucide-archive" label="Confirmer l'archivage" :loading="busy" data-test="card-archive-confirm" @click="emit('archive')" />
      <UButton size="sm" color="neutral" variant="ghost" label="Annuler" @click="confirming = false" />
    </template>
  </div>
</template>
