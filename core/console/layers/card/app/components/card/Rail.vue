<script setup lang="ts">
// Le rail d'une carte : ses faits (board, état, qui l'a créée, quand), de quoi changer son état (sur un board, un de ses états, ceux qu'il
// refuse grisés avec leur raison ; sans board, un mot), les sessions qu'elle possède (chacune mène à sa page), et l'archiver (en deux
// temps ; elle est gardée avec son journal, mais son état ne change plus).
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ detail: CardDetail; busy: boolean; failure: string }>();
const emit = defineEmits<{ state: [to: string]; archive: [] }>();
const next = ref("");
const confirming = ref(false);
const card = computed(() => props.detail.card);
const facts = computed(() => [
  { label: "Board", value: card.value.board },
  { label: "État", value: card.value.state, mono: true },
  { label: "Créée par", value: card.value.requester },
  { label: "Créée", value: shortTime(card.value.created_at) },
  { label: "Modifiée", value: shortTime(card.value.updated_at) },
  ...(card.value.archived_at ? [{ label: "Archivée", value: shortTime(card.value.archived_at) }] : []),
]);
function submit() { if (next.value.trim()) { emit("state", next.value.trim()); next.value = ""; } }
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
      <UButton type="submit" size="sm" color="neutral" variant="outline" label="Changer" :loading="busy" :disabled="!next.trim()" />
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
