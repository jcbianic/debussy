<script setup lang="ts">
// A lane's rail: where it can go (the states its board offers it, those it refuses greyed out with their reason: BaseMoves), what it is
// doing (its activity, as the brick weighed it, its last progress and what its sessions cost), its orchestrator (its status; told here:
// the first message starts it, and a type that declares none says so), its sessions (each leads to its page), and archiving it
// (BaseArchive: two steps, with the reason it is archived for, if the Director gives one); archived, a lane says that its state no
// longer changes. Presenter: it takes the lane's detail, which the brick computed, and emits what the Director asked for.
import type { LaneDetail } from "../../utils/lanes";

const props = defineProps<{ detail: LaneDetail; busy: boolean; failure: string; telling?: boolean; told?: string }>();
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const emit = defineEmits<{ state: [to: string]; archive: [reason: string]; tell: [] }>();
const activity = computed(() => props.detail.activity);
const gives = computed(() => !!props.detail.type?.orchestrator);   // its type declares an orchestrator
const facts = computed(() => [
  { label: "Activité", value: tileActivity(activity.value.word).label },
  ...(activity.value.progress ? [{ label: "Avancement", value: activity.value.progress }] : []),
  ...(activity.value.orchestrator || activity.value.cost_usd ? [{ label: "Coût", value: usd(activity.value.cost_usd), mono: true }] : []),
]);
</script>

<template>
  <BaseFold title="État" icon="i-lucide-milestone">
    <p v-if="detail.lane.archived_at" class="rail-note" data-test="lane-frozen">Archivée : son état ne change plus.</p>
    <BaseMoves v-else-if="detail.moves.length" :moves="detail.moves" :busy="busy" data-test="lane-move" @move="(to) => emit('state', to)" />
    <p v-else class="rail-note" data-test="lane-stuck">Aucun déplacement n'est proposé.</p>
  </BaseFold>
  <BaseFold title="Activité" icon="i-lucide-activity"><BaseFacts :facts="facts" data-test="lane-activity" /></BaseFold>
  <BaseFold title="Orchestrateur" icon="i-lucide-route">
    <p v-if="detail.orchestrator" class="lane-orchestrator" data-test="lane-orchestrator">
      <SessionLink :session="detail.orchestrator" />
      <BasePill>{{ detail.orchestrator.status }}</BasePill>
    </p>
    <p v-else-if="!gives" class="rail-note" data-test="lane-no-orchestrator">Son type n'en donne pas : la lane avance à la main.</p>
    <p v-else class="rail-note" data-test="lane-unstarted">Pas encore lancé : le premier message le démarre ; une lane qui n'attend rien ne coûte rien.</p>
    <BaseComposer v-if="gives" v-model="message" v-model:files="files" :busy="telling" :failure="told" :rows="3" :label="detail.orchestrator ? 'Lui parler' : 'Le lancer'"
      placeholder="Ce qu'il doit savoir ou faire" data-test="lane-tell" @submit="emit('tell')" />
  </BaseFold>
  <BaseFold title="Sessions" icon="i-lucide-radar" :count="detail.sessions.length">
    <ul v-if="detail.sessions.length" class="lane-sessions" data-test="lane-sessions">
      <li v-for="s in detail.sessions" :key="s.id">
        <SessionLink :session="s" />
        <BasePill>{{ s.status }}</BasePill>
      </li>
    </ul>
    <p v-else class="rail-note">Aucune session : son orchestrateur n'est pas lancé (owner <code>lane:{{ detail.lane.id }}</code>).</p>
  </BaseFold>
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  <BaseArchive v-if="!detail.lane.archived_at" :busy="busy" ask-reason="Pourquoi ? (facultatif)" @archive="(reason) => emit('archive', reason)" />
</template>
