<script setup lang="ts">
// The verdict of a card, in a panel the layout holds (like the steward's one on a board): the card's title and a way to its page. The body is
// one reading zone, the only part that scrolls: a bar of tabs when there are several (a piece each, the last deposit the verdict is taken on,
// markdown formatted, a link drawn as the card's page draws it, then the answers the Director gave to its questionnaire). The foot stays put: the card's own decisions (CardDecisions,
// as its page draws them), a failure, « Carte suivante ». A card with no verdict to take (already taken, or its handler owes a deposit) says
// so in the foot and offers none; once its verdict is taken, « Carte suivante » is the main button. Presenter: the page reads and acts (useCardDecidePanel).
import type { CardChoice } from "../../utils/cards";

const props = defineProps<{
  detail: CardDetail | null; pieces: readonly CardArtifact[]; texts: Record<number, string>; answers: readonly CardQuestion[]; left: number; busy: boolean; failure: string;
}>();
const { t } = useI18n();
const tongue = useTongue();
const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ decide: [choice: CardChoice]; skip: [] }>();

const tabs = computed(() => cardDecideTabs(props.pieces, props.answers, tongue.value));
const picked = ref("");
const tab = computed(() => (tabs.value.some((t) => t.id === picked.value) ? picked.value : (tabs.value[0]?.id ?? "")));   // the first, when the picked one is gone
watch(() => props.detail?.card.id, () => { picked.value = ""; });   // another card: back to the first
const shown = computed(() => props.pieces.filter((p) => `piece:${p.id}` === tab.value));
</script>

<template>
  <USlideover v-model:open="open" :title="detail?.card.title ?? t('card.decide.reading')" :description="detail ? t('card.decide.about', { board: detail.board_name, n: detail.card.id }) : ''"
              :ui="{ content: 'card-decide', body: 'card-decide__body', footer: 'card-decide__foot' }">
    <template #actions>
      <UButton v-if="detail" :to="cardPath(detail.card)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('card.decide.page')" data-test="card-decide-page" />
    </template>
    <template #body>
      <BaseEmpty v-if="!detail" data-test="card-decide-reading">{{ t("card.decide.reading") }}</BaseEmpty>
      <div v-else class="card-decide__layout">
        <BaseSegmented v-if="tabs.length > 1" :model-value="tab" :options="tabs" :label="t('card.decide.pieces')" data-test="card-decide-tabs" @update:model-value="picked = $event" />
        <div class="card-decide__read" data-test="card-decide-read">
          <section v-for="p in shown" :key="p.id" class="card-decide__piece" data-test="card-decide-piece">
            <h3 class="card-decide__name" data-test="card-decide-piece-name">{{ p.name }}</h3>
            <BaseMarkdown v-if="cardArtifactIsMarkdown(p) && texts[p.id] !== undefined" :text="texts[p.id]!" class="card-doc card-doc--md" />
            <pre v-else-if="cardArtifactIsText(p) && texts[p.id] !== undefined" class="card-doc">{{ texts[p.id] }}</pre>
            <p v-else-if="cardArtifactIsText(p)" class="card-decide__quiet">{{ t("card.decide.fileReading") }}</p>
            <CardLink v-else-if="p.url" :link="p" />
            <NuxtLink v-else :to="cardArtifactPath(detail.card, p.type, detail.groups.flatMap((g) => g.types).find((t) => t.type === p.type)?.versions.at(-1)?.n ?? 1)" class="card-link">{{ t("card.decide.seeDeposit") }}</NuxtLink>
          </section>
          <section v-if="tab === 'answers'" class="card-decide__answers" :aria-label="t('card.decide.theirAnswers')">
            <CardQuestionAnswered v-for="q in answers" :key="q.id" :question="q" />
          </section>
        </div>
      </div>
    </template>
    <template #footer>
      <div v-if="detail" class="card-decide__foot-in" data-test="card-decide-foot">
        <CardDecisions v-if="detail.awaited.length" :decisions="detail.awaited" :card="detail.card" :board-icon="detail.board_icon" :board-name="detail.board_name" :busy="busy" failure=""
                       :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" @decide="(c) => emit('decide', c)" />
        <BaseNotice v-else tone="info" icon="i-lucide-gavel" data-test="card-decide-nothing">{{ cardDecideNothing(detail, tongue) }}</BaseNotice>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="card-decide-failure">{{ failure }}</BaseNotice>
        <UButton v-if="left > 0" :color="detail.awaited.length ? 'neutral' : 'primary'" :variant="detail.awaited.length ? 'outline' : 'solid'" icon="i-lucide-chevrons-right"
                 :label="cardDecideNextText(left, tongue)" :autofocus="!detail.awaited.length" data-test="card-decide-next" @click="emit('skip')" />
      </div>
    </template>
  </USlideover>
</template>
