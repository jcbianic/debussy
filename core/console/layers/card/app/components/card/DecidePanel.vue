<script setup lang="ts">
// The verdict of a card, in a panel the layout holds (like the master's one on a board): the card's title and a way to its page; above, the pieces the
// verdict is taken on (the last deposit of each, markdown formatted), then the answers the Director gave to its questionnaire, and at the
// foot the card's own decisions (CardDecisions, as its page draws them). A card with no verdict to take (already taken, or its
// orchestrator owes a deposit) says so and offers none. « Carte suivante » leaves it for the next card that awaits a verdict. Presenter:
// the page reads and acts (useCardDecidePanel).
import type { CardChoice } from "../../utils/cards";

defineProps<{
  detail: CardDetail | null; pieces: readonly CardArtifact[]; texts: Record<number, string>; answers: readonly CardQuestion[]; left: number; busy: boolean; failure: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ decide: [choice: CardChoice]; skip: [] }>();
</script>

<template>
  <USlideover v-model:open="open" :title="detail?.card.title ?? 'La carte se lit…'" :description="detail ? `${detail.board_name} · n° ${detail.card.id}` : ''"
              :ui="{ content: 'card-decide', body: 'card-decide__body' }">
    <template #actions>
      <UButton v-if="detail" :to="cardPath(detail.card)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" label="Sa page" data-test="card-decide-page" />
    </template>
    <template #body>
      <BaseEmpty v-if="!detail" data-test="card-decide-reading">La carte se lit…</BaseEmpty>
      <div v-else class="card-decide__layout">
        <section v-for="p in pieces" :key="p.id" class="card-decide__piece" data-test="card-decide-piece">
          <h3 class="card-decide__name" data-test="card-decide-piece-name">{{ p.name }}</h3>
          <BaseMarkdown v-if="cardArtifactIsMarkdown(p) && texts[p.id] !== undefined" :text="texts[p.id]!" class="card-doc card-doc--md" />
          <pre v-else-if="cardArtifactIsText(p) && texts[p.id] !== undefined" class="card-doc">{{ texts[p.id] }}</pre>
          <p v-else-if="cardArtifactIsText(p)" class="card-decide__quiet">Le fichier se lit…</p>
          <NuxtLink v-else :to="cardArtifactPath(detail.card, p.type, detail.groups.flatMap((g) => g.types).find((t) => t.type === p.type)?.versions.at(-1)?.n ?? 1)" class="card-link">Voir ce dépôt sur la page de la carte</NuxtLink>
        </section>
        <section v-if="answers.length" class="card-decide__answers" aria-label="Ses réponses">
          <CardQuestionAnswered v-for="q in answers" :key="q.id" :question="q" />
        </section>
        <CardDecisions v-if="detail.awaited.length" :decisions="detail.awaited" :card="detail.card" :board-icon="detail.board_icon" :board-name="detail.board_name" :busy="busy" failure=""
                       :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" @decide="(c) => emit('decide', c)" />
        <BaseNotice v-else tone="info" icon="i-lucide-gavel" data-test="card-decide-nothing">{{ cardDecideNothing(detail) }}</BaseNotice>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="card-decide-failure">{{ failure }}</BaseNotice>
        <UButton v-if="left > 0" color="neutral" variant="outline" icon="i-lucide-chevrons-right" :label="cardDecideNextText(left)" data-test="card-decide-next" @click="emit('skip')" />
      </div>
    </template>
  </USlideover>
</template>
