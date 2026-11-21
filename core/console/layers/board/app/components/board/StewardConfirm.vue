<script setup lang="ts">
// The confirmation a steward's menu opens over its panel: relieving (a reason required, the keeper to relieve when a task steward has several,
// what its new session is told), suspending (what the post holds back from then on) or resuming (the notices that leave at once). It sends nothing:
// it emits `confirm`; the brick's refusal is shown in its own words, and what was typed stays. Presenter: the page holds the reason and the act.
import type { BoardKeeper, BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ kind: "" | "relieve" | "suspend" | "resume"; entry: BoardStewardState; stateLabel: string; now: number; busy: boolean; failure: string }>();
const reason = defineModel<string>("reason", { required: true });
const keeperName = defineModel<string>("keeper", { required: true });
const emit = defineEmits<{ close: []; confirm: [] }>();
const open = computed({ get: () => !!props.kind, set: (v: boolean) => { if (!v) emit("close"); } });
const keeper = computed<BoardKeeper | undefined>(() => props.entry.keepers.find((k) => k.name === keeperName.value) ?? props.entry.keepers[0]);
const kept = computed(() => (keeper.value ? boardKeptText(keeper.value) : ""));
const held = computed(() => boardHeldCards(props.entry));
const due = computed(() => boardDueSoon(props.entry, props.now));
const former = computed(() => props.entry.agents.find((a) => a.name === keeper.value?.name)?.current?.name ?? "");
const title = computed(() => {
  if (props.kind === "relieve") return `Relever ${props.entry.kind === "task" ? keeper.value?.name ?? "" : props.entry.post.agents[0]?.agent ?? ""} ?`;
  if (props.kind === "suspend") return props.entry.kind === "task" ? "Suspendre le task steward ?" : `Suspendre le stage steward de ${props.stateLabel} ?`;
  return "Reprendre la veille ?";
});
const ready = computed(() => props.kind !== "relieve" || !!reason.value.trim());
const submit = () => { if (ready.value) emit("confirm"); };
</script>

<template>
  <UModal v-if="kind" v-model:open="open" :title="title">
    <template #body>
      <form class="form-stack steward-confirm" :data-kind="kind" data-test="steward-confirm" @submit.prevent="submit">
        <template v-if="kind === 'relieve'">
          <ul>
            <li>Une session neuve du même agent prend le poste<template v-if="former"> ; <b>{{ former }}</b> est archivée</template>.</li>
            <li data-test="steward-confirm-kept">{{ kept ? `Elle reçoit, en données, les cartes qu'il garde : ${kept}.` : "Il ne garde aucune carte." }}</li>
            <li>Le fichier du board et les cartes ne changent pas.</li>
          </ul>
          <fieldset v-if="entry.keepers.length > 1" class="steward-confirm__who" data-test="steward-confirm-keepers">
            <legend>Le gardien à relever</legend>
            <label v-for="k in entry.keepers" :key="k.name"><input v-model="keeperName" type="radio" name="keeper" :value="k.name" :data-test="`steward-confirm-keeper-${k.name}`">{{ k.name }}</label>
          </fieldset>
          <UFormField label="Motif (obligatoire, dit à la relève)">
            <UTextarea v-model="reason" class="field-wide" placeholder="Ex. : son contexte est plein, il tourne en rond sur la n° 57." autofocus data-test="steward-confirm-reason" />
          </UFormField>
        </template>
        <template v-else-if="kind === 'suspend'">
          <p data-test="steward-confirm-says">Tant qu'il est suspendu, rien ne lui est dit. Les avis qui arrivent sont <b>retenus</b><template v-if="due.length"> : {{ due.length > 1 ? `${due.length} sont dus` : "1 est dû" }} dans l'heure ({{ due.map((c) => `n° ${c.card}`).join(", ") }})</template> ; ils partiront d'un coup à la reprise.</p>
          <p>Une session déjà au travail continue : rien n'est arrêté.<template v-if="entry.kind === 'task'"> Vaut pour tout le poste : ses {{ entry.keepers.length > 1 ? `${entry.keepers.length} gardiens` : "gardiens" }}.</template></p>
          <p>Sur cette machine seulement ; le fichier du board ne change pas.</p>
        </template>
        <template v-else>
          <p data-test="steward-confirm-says"><b>{{ entry.held > 1 ? `${entry.held} avis retenus partent` : `${entry.held} avis retenu part` }} maintenant, d'un coup</b><template v-if="held.length"> : {{ held.map((c) => `n° ${c.card} « ${c.title} »`).join(", ") }}</template>.</p>
          <p v-if="entry.kind === 'task'" data-test="steward-confirm-born">De nouveaux task stewards peuvent naître, un par tranche de {{ entry.pool }} cartes.</p>
        </template>
        <UAlert v-if="failure" color="error" variant="subtle" :title="failure" />
        <div class="steward-confirm__acts">
          <UButton label="Annuler" color="neutral" variant="outline" data-test="steward-confirm-cancel" @click="$emit('close')" />
          <UButton type="submit" :label="kind === 'relieve' ? 'Relever' : kind === 'suspend' ? 'Suspendre' : 'Reprendre'" :color="kind === 'resume' ? 'primary' : 'error'" :loading="busy" :disabled="!ready" data-test="steward-confirm-ok" />
        </div>
      </form>
    </template>
  </UModal>
</template>
