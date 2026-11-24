<script setup lang="ts">
// The verdict of a card, in a panel the layout holds (like the steward's one on a board): the card's title and a way to its page. The body is
// one reading zone, the only part that scrolls: a bar of tabs when there are several (a piece each, the last deposit of each of the card's artifacts: those the verdict
// is taken on first, marked by the gavel and a badge, then the others in the board's order; markdown formatted, text as is, images (an image's version, a demo's captures) in a grid, a click on one opening them in a BaseViewer in its place, a video in its player, a prototype in its frame (its proposal stays the card page's), a link drawn as the card's page draws it, what it cannot draw as a link to the card's page; then the answers the Director gave to its questionnaire). The foot stays put: the card's own decisions (CardDecisions,
// as its page draws them), a failure, « Geler » (not on a frozen card) and « Carte suivante ». A card with no verdict to take (already taken, or its handler owes a deposit) says
// so in the foot and offers none; once its verdict is taken, « Carte suivante » is its main button. The panel chains from card to card (useCardDecidePanel changes the card, this presenter says how): the new
// card's title, description and body slide in from the right (`data-move`, played by the CSS from the tokens `--sk-move*`; only the entry moves, the exit is at once) while the foot is `inert` (no sign: no grey, no cursor), so that
// a second click cannot land on the card that is going; then the focus is on the title, a live region says « Carte #n : … » and the number is
// marked a moment (coloured under reduced motion, which has no slide, only a fade). None of it on the first opening.
// « Agrandir » (before « Sa page ») widens the panel to the whole window, the reading and the foot in a centred column of about 75 characters: the choice
// lasts the whole series (the panel stays mounted from card to card) and goes when it closes; Escape closes the viewer first, then narrows the panel, then closes it (the panel's own
// handler on its content, no listener on the document). Under 768 px the panel is already the whole screen: the CSS hides the button.
// Presenter: the page reads and acts (useCardDecidePanel).
import type { CardChoice, CardDecidePiece } from "../../utils/cards";

const props = defineProps<{
  detail: CardDetail | null; pieces: readonly CardDecidePiece[]; texts: Record<number, string>; answers: readonly CardQuestion[]; left: number; busy: boolean; failure: string;
}>();
const { t } = useI18n();
const tongue = useTongue();
const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ decide: [choice: CardChoice]; skip: []; freeze: [] }>();

const wide = ref(false);
watch(open, (o) => { if (!o) wide.value = false; });
const viewing = ref<number | undefined>(undefined);   // the image shown in the viewer (none: the viewer is closed)
const narrowFirst = (e: Event) => {   // Escape: close the viewer, else narrow the panel, and keep it open
  if (viewing.value !== undefined) { e.preventDefault(); viewing.value = undefined; } else if (wide.value) { e.preventDefault(); wide.value = false; }
};
// The tooltip of « Agrandir » is a layer above the panel while the pointer rests on the button: it takes the Escape (and closes), the panel's handler never hears it. So it
// answers for the panel: narrow it if it is wide, else close it.
const escapeFromTip = () => { if (viewing.value !== undefined) viewing.value = undefined; else if (wide.value) wide.value = false; else open.value = false; };

const tabs = computed(() => cardDecideTabs(props.pieces, props.answers, tongue.value));
const picked = ref("");
const tab = computed(() => (tabs.value.some((t) => t.id === picked.value) ? picked.value : (tabs.value[0]?.id ?? "")));   // the first, when the picked one is gone
watch(tab, () => { viewing.value = undefined; });

// Another card: back to the first tab, and an arrival (the slide, then the focus, the announcement and the mark) unless it is the first opening.
const arriving = ref(false);   // another card is here, its entry going: `data-move` is on what slides and the foot is inactive
const marked = ref(false);
const live = ref("");
const title = ref<HTMLElement | null>(null);
let timer: ReturnType<typeof setTimeout> | undefined;
let entry: ReturnType<typeof setTimeout> | undefined;
onBeforeUnmount(() => { clearTimeout(timer); clearTimeout(entry); });
watch(() => props.detail?.card.id, (now, was) => {
  picked.value = "";
  viewing.value = undefined;
  if (now && was && now !== was) {
    arriving.value = true;
    clearTimeout(entry);
    entry = setTimeout(entered, moveMs());   // the CSS plays the slide; its length is the token's
  }
}, { flush: "pre" });
const entered = async () => {
  if (!arriving.value) return;
  arriving.value = false;
  if (!props.detail) return;
  live.value = t("card.arrived", { n: props.detail.card.id, title: props.detail.card.title });
  marked.value = true;
  clearTimeout(timer);
  timer = setTimeout(() => { marked.value = false; }, 1500);
  await nextTick();
  title.value?.focus();
};
const shown = computed(() => props.pieces.filter((p) => `piece:${p.deposit.id}` === tab.value));
</script>

<template>
  <USlideover v-model:open="open" :title="detail?.card.title ?? t('card.decide.reading')" :description="detail ? t('card.decide.about', { board: detail.board_name, n: detail.card.id }) : ''"
              :content="{ onEscapeKeyDown: narrowFirst }"
              :ui="{ content: wide ? 'card-decide card-decide--wide' : 'card-decide', body: 'card-decide__body', footer: 'card-decide__foot' }">
    <template #title>
      <span :key="detail?.card.id" ref="title" tabindex="-1" class="card-decide__title" :data-move="arriving ? 'forward' : undefined" data-test="card-decide-title">{{ detail?.card.title ?? t("card.decide.reading") }}</span>
    </template>
    <template #description>
      <span v-if="detail" :key="detail.card.id" class="card-decide__about" :data-move="arriving ? 'forward' : undefined">
        <i18n-t keypath="card.decide.about" tag="span">
          <template #board>{{ detail.board_name }}</template>
          <template #n><span :data-arrived="marked ? '' : undefined" class="card-decide__n">{{ detail.card.id }}</span></template>
        </i18n-t>
      </span>
    </template>
    <template #actions>
      <UTooltip :text="wide ? t('card.decide.narrow') : t('card.decide.widen')" :content="{ onEscapeKeyDown: escapeFromTip }">
        <UButton size="sm" color="neutral" variant="ghost" class="card-decide__widen" :icon="wide ? 'i-lucide-minimize' : 'i-lucide-maximize'" :aria-label="wide ? t('card.decide.narrow') : t('card.decide.widen')"
                 :aria-pressed="wide" data-test="card-decide-widen" @click="wide = !wide" />
      </UTooltip>
      <UButton v-if="detail" :to="cardPath(detail.card)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('card.decide.page')" data-test="card-decide-page" />
    </template>
    <template #body>
      <p class="sr-only" aria-live="polite" data-test="card-decide-live">{{ live }}</p>
      <BaseEmpty v-if="!detail" key="reading" data-test="card-decide-reading">{{ t("card.decide.reading") }}</BaseEmpty>
      <div v-else :key="detail.card.id" class="card-decide__layout" :data-move="arriving ? 'forward' : undefined">
        <BaseSegmented v-if="tabs.length > 1" :model-value="tab" :options="tabs" :label="t('card.decide.pieces')" data-test="card-decide-tabs" @update:model-value="picked = $event" />
        <div class="card-decide__read" data-test="card-decide-read">
          <section v-for="p in shown" :key="p.deposit.id" class="card-decide__piece" data-test="card-decide-piece">
            <h3 class="card-decide__name"><span data-test="card-decide-piece-name">{{ p.deposit.name }}</span><span v-if="p.aimed" class="card-decide__aimed" data-test="card-decide-aimed">{{ t("card.decide.aimed") }}</span></h3>
            <template v-if="p.shows === 'link'">
              <CardLink v-if="p.deposit.url" :link="p.deposit" />
              <NuxtLink v-else :to="cardArtifactPath(detail.card, p.deposit.type, p.version)" class="card-link">{{ t("card.decide.seeDeposit") }}</NuxtLink>
            </template>
            <BaseViewer v-else-if="p.shows === 'image' && viewing !== undefined" :count="p.images.length" :index="viewing" autofocus data-test="card-decide-viewer"
                        @step="viewing = viewerStepped(viewing!, $event, p.images.length)">
              <template #bar>
                <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :label="t('card.versions.close')" data-test="card-decide-viewer-close" @click="viewing = undefined" />
              </template>
              <template #default>
                <figure class="card-file">
                  <div class="viewer__stage"><img :src="cardArtifactUrl(detail.card.id, p.images[viewing]!.id)" :alt="p.images[viewing]!.name" :data-svg="cardArtifactIsSvg(p.images[viewing]!) || undefined"></div>
                  <figcaption>{{ p.images[viewing]!.name }}</figcaption>
                </figure>
              </template>
            </BaseViewer>
            <div v-else-if="p.shows === 'image'" class="card-version__files" data-test="card-decide-images">
              <figure v-for="(img, i) in p.images" :key="img.id" class="card-file">
                <button type="button" class="card-file__open" :aria-label="t('card.versions.enlarge')" data-test="card-decide-image-open" @click="viewing = i">
                  <img :src="cardArtifactUrl(detail.card.id, img.id)" :alt="img.name" :data-svg="cardArtifactIsSvg(img) || undefined" loading="lazy">
                </button>
              </figure>
            </div>
            <figure v-else-if="p.shows === 'video'" class="card-file" data-wide>
              <video :src="cardArtifactUrl(detail.card.id, p.deposit.id)" controls preload="metadata" :aria-label="p.deposit.name" data-test="card-decide-video" />
            </figure>
            <CardPrototype v-else-if="p.shows === 'prototype'" :src="cardArtifactUrl(detail.card.id, p.deposit.id)" :title="p.deposit.name" />
            <p v-else-if="texts[p.deposit.id] === undefined" class="card-decide__quiet">{{ t("card.decide.fileReading") }}</p>
            <BaseMarkdown v-else-if="p.shows === 'markdown'" :text="texts[p.deposit.id]!" class="card-doc card-doc--md" />
            <pre v-else class="card-doc">{{ texts[p.deposit.id] }}</pre>
          </section>
          <section v-if="tab === 'answers'" class="card-decide__answers" :aria-label="t('card.decide.theirAnswers')">
            <CardQuestionAnswered v-for="q in answers" :key="q.id" :question="q" />
          </section>
        </div>
      </div>
    </template>
    <template #footer>
      <div v-if="detail" class="card-decide__foot-in" :inert="arriving || undefined" data-test="card-decide-foot">
        <CardDecisions v-if="detail.awaited.length" :key="detail.card.id" :decisions="detail.awaited" :groups="detail.groups" :busy="busy" failure=""
                       :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" @decide="(c) => emit('decide', c)" />
        <BaseNotice v-else tone="info" icon="i-lucide-gavel" data-test="card-decide-nothing">{{ cardDecideNothing(detail, tongue) }}</BaseNotice>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="card-decide-failure">{{ failure }}</BaseNotice>
        <UButton v-if="detail.activity.word !== 'paused'" :disabled="busy" color="neutral" variant="outline" icon="i-lucide-snowflake" :label="t('card.decide.freeze')" :title="t('card.decide.freezeHint')"
                 :aria-label="t('card.decide.freezeHint')" data-test="card-decide-freeze" @click="emit('freeze')" />
        <UButton v-if="left > 0" :disabled="busy" :color="detail.awaited.length ? 'neutral' : 'primary'" :variant="detail.awaited.length ? 'outline' : 'solid'" icon="i-lucide-chevrons-right"
                 :label="cardDecideNextText(left, tongue)" :autofocus="!detail.awaited.length" data-test="card-decide-next" @click="emit('skip')" />
      </div>
    </template>
  </USlideover>
</template>
