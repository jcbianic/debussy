<script setup lang="ts">
// The list's rail when a session is chosen: its preview. Its name and its status, who owns it and who asked for it, what describes it,
// what it cost; its sub-sessions (listed when its row is unfolded, otherwise a button that unfolds it); a way to open it. The cross
// goes back to the state of the sessions. Its id is copied (`copy`), never read.
import type { SessionView } from "../../utils/sessions";
const { shortTime } = useFormat();

const props = defineProps<{ session: SessionView; subSessions?: SessionView[]; now: number }>();
const emit = defineEmits<{ close: []; select: [id: string]; toggle: [id: string]; copy: [id: string] }>();
const facts = computed(() => {
  const s = props.session;
  return [
    { label: "Titre", value: s.title },
    { label: "Owner", value: s.owner_name },
    { label: "Demandée par", value: s.requester_name },
    { label: "Modèle", value: modelLabel(s) },
    { label: "Dossier", value: s.cwd, mono: true },
    { label: "Rôle", value: s.role },
    { label: "Fil", value: s.thread },
    { label: "Runs", value: s.runs },
    { label: "Démarrée", value: shortTime(s.started_at) },
    { label: "Durée", value: duration(s.started_at, s.ended_at, props.now) },
    { label: "Coût", value: usd(s.cost_usd) },
  ];
});
</script>

<template>
  <div class="rail-tools">
    <span class="sess-peek__label">Aperçu</span>
    <UButton size="xs" variant="ghost" color="neutral" icon="i-lucide-x" aria-label="Revenir à l'état des sessions" data-test="peek-close" @click="emit('close')" />
  </div>
  <div class="sess-peek" data-test="peek">
    <h2 class="sess-peek__name" :title="session.label || session.name">{{ session.label || session.name }}</h2>
    <p class="sess-peek__status"><SessionStatus :status="session.status" :pending="session.pending" /><small v-if="session.archived" class="sess-tag">archivée</small><BaseCopyId :id="session.id" @copy="(id) => emit('copy', id)" /></p>
    <BaseFacts :facts="facts" />
  </div>
  <BaseFold v-if="session.sub_sessions" title="Sous-sessions" icon="i-lucide-git-fork" :count="session.sub_sessions">
    <ul v-if="subSessions" class="sess-subs" data-test="sub-sessions">
      <li v-for="c in subSessions" :key="c.id">
        <button type="button" @click="emit('select', c.id)"><SessionStatus :status="c.status" /><span class="sess-subs__name" :title="c.label || c.name">{{ c.label || c.name }}</span></button>
        <span class="num">{{ usd(c.cost_usd) }}</span>
      </li>
    </ul>
    <button v-else type="button" class="sess-subs__show" @click="emit('toggle', session.id)">Les afficher dans la table</button>
  </BaseFold>
  <div class="sess-peek__actions">
    <UButton :to="sessionPath(session)" icon="i-lucide-arrow-up-right" data-test="open">Ouvrir</UButton>
  </div>
</template>
