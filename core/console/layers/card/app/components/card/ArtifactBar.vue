<script setup lang="ts">
// The bar of the artifacts, at the head of the content in focus and out of it (523): a tab per artifact, under the stage it belongs to, a dot (and its words) on what waits for the Director's answer, `n / N` with ‹ and ›, and the tab
// open kept in view when the tabs overflow. With a `stage` (the one chosen in the rail) the bar holds that stage's pieces and the stray ones, names no stage, and keeps « +N attendues » (the pieces expected, dotted) apart.
// « Échange » (526) leads it, fixed, outside the strip that scrolls, with a link to the handler's session: the talk is always one click away, the leftmost control (it is no tab). What the page alone knows arrives by slots: `tools` (the card's own views, the Diff among them, in the same tablist, after the pieces; `tools` names them, for the tab order),
// `end` (« Revue N », « Déplier », in focus only), `ask` (the hand of a piece expected and the icons of the tray: what asks a wish is the page's, 536). ← and → move the focus along the tabs, a button's own Enter or click opens.
import { type CardDetail, CARD_TALK_TAB } from "../../utils/cards.ts";

const props = withDefaults(defineProps<{ detail: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract" | "demands" | "handler" | "card" | "type">>; tab: string; stage?: string; tools?: readonly string[]}>(), { tools: () => [], stage: undefined });
const emit = defineEmits<{ tab: [tab: string] }>();
const slots = useSlots();
const { t } = useI18n();
const bar = computed(() => cardArtifactBar(props.detail, props.tab, props.stage));
const named = computed(() => props.detail.course.find((g) => g.stage === props.stage)?.label ?? "");
const more = ref(false);   // the expected pieces, shown
watch(() => props.stage, () => { more.value = false; });
const tongue = useTongue();
/** A wish is asked from an open card alone (536); what asks it is the page's, given by the `ask` slot. */
const askable = computed(() => !!slots.ask && !props.detail.card?.archived_at);
const tabs = useTemplateRef<HTMLElement>("tabs");
/** The tabs drawn, in order: the pieces of the bar, the expected ones once shown, then the tools. */
const shown = computed(() => [...bar.value.groups.flatMap((g) => g.tabs.map((x) => x.tab)), ...(more.value ? bar.value.expected.map((x) => x.tab) : []), ...props.tools]);
/** The one tab in the tab order: the open one when it is drawn, else the first drawn (a piece, else a tool): the open piece may be another stage's, and the bar then holds none of it. */
const entry = computed(() => (shown.value.includes(props.tab) ? props.tab : shown.value[0] ?? ""));
const stop = (x: string) => entry.value === x;
const onKey = (e: KeyboardEvent) => cardRoveFocus(e, ["ArrowLeft", "ArrowRight"]);
/** The open tab, brought into view in the strip: at the mount and when the tab changes. The strip alone scrolls: `scrollIntoView` would scroll the window too, under the Director's pointer (card 532). */
const show = () => {
  const strip = tabs.value, tab = strip?.querySelector<HTMLElement>("[aria-selected=true]");
  if (!strip || !tab) return;
  const at = strip.getBoundingClientRect(), it = tab.getBoundingClientRect();
  if (it.right > at.right) strip.scrollLeft += it.right - at.right;
  else if (it.left < at.left) strip.scrollLeft -= at.left - it.left;
};
onMounted(show);
watch(() => props.tab, show, { flush: "post" });
</script>

<template>
  <nav class="card-artifact-bar" :aria-label="stage === undefined ? t('card.bar.label') : t('card.bar.stageTabs', { stage: named })" data-test="card-artifact-bar">
    <div class="card-artifact-bar__lead">
      <UButton :label="t('card.tabs.talk')" :title="t('card.tabs.talkTitle')" icon="i-lucide-messages-square" size="xs" color="neutral" :variant="tab === CARD_TALK_TAB ? 'solid' : 'outline'" :aria-pressed="tab === CARD_TALK_TAB" data-test="card-bar-talk" :data-tab="CARD_TALK_TAB" @click="emit('tab', CARD_TALK_TAB)" />
      <SessionLink v-if="detail.handler" :session="detail.handler" class="card-artifact-bar__session" data-test="card-course-session" />
      <small v-else class="card-artifact-bar__session" data-test="card-course-no-session">{{ t("card.course.noSession") }}</small>
    </div>
    <div ref="tabs" class="card-artifact-bar__tabs" role="tablist" data-test="card-bar-tabs" @keydown="onKey">
      <template v-for="g in bar.groups" :key="g.key">
        <span v-if="g.stage && stage === undefined" class="card-artifact-bar__stage" role="presentation" data-test="card-bar-stage">{{ g.stage }}</span>
        <button
          v-for="x in g.tabs" :id="`card-tab-${x.tab}`" :key="x.tab" type="button" role="tab" class="card-artifact-bar__tab" :aria-selected="tab === x.tab" :tabindex="stop(x.tab) ? 0 : -1"
          :data-tab="x.tab" :data-test="`card-tab-${x.tab}`" @click="emit('tab', x.tab)"
        >{{ x.label || t("card.tabs.diff") }}<span v-if="cardDemandMark(detail.demands ?? [], x.tab, tongue)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :title="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :data-missing="detail.demands?.some((d) => d.type === x.tab && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span><i v-if="x.awaits" class="card-artifact-bar__dot" aria-hidden="true" /><span v-if="x.awaits" class="sr-only" data-test="card-bar-awaits">{{ t("card.bar.awaits") }}</span></button>
      </template>
      <span v-if="stage !== undefined && !bar.groups.some((g) => g.key)" class="card-artifact-bar__none" data-test="card-bar-none">{{ t("card.bar.none", { stage: named }) }}</span>
      <template v-if="more">
        <template v-for="x in bar.expected" :key="x.tab">
          <button :id="`card-tab-${x.tab}`" type="button" role="tab" class="card-artifact-bar__tab card-artifact-bar__tab--expected" :aria-selected="tab === x.tab" :tabindex="stop(x.tab) ? 0 : -1" data-expected="true" :data-tab="x.tab" :data-test="`card-tab-${x.tab}`" @click="emit('tab', x.tab)">{{ x.label }}<span v-if="cardDemandMark(detail.demands ?? [], x.tab, tongue)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :title="cardDemandMark(detail.demands ?? [], x.tab, tongue)" :data-missing="detail.demands?.some((d) => d.type === x.tab && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span></button>
          <slot v-if="askable" name="ask" :type="x.tab" :label="x.label" icon="i-lucide-hand-helping" />
        </template>
      </template>
      <button v-if="bar.expected.length" type="button" class="card-artifact-bar__more" :aria-pressed="more" :title="more ? t('card.bar.hideExpected') : undefined" data-test="card-bar-expected" @click="more = !more">{{ t("card.bar.expected", { n: bar.expected.length }, bar.expected.length) }}</button>
      <span v-if="askable && bar.offered.length" class="card-artifact-bar__offered" role="group" :aria-label="t('card.bar.offered')" data-test="card-bar-offered">
        <slot v-for="x in bar.offered" :key="x.tab" name="ask" :type="x.tab" :label="x.label" :icon="formIconClass(x.form)" />
      </span>
      <slot name="tools" :stop="stop" />
    </div>
    <div class="card-artifact-bar__pos num" role="group" :aria-label="t('card.bar.position')">
      <button type="button" :disabled="!bar.prev" :aria-label="t('card.bar.prev')" :title="`${t('card.bar.prev')} [`" data-test="card-bar-prev" @click="bar.prev && emit('tab', bar.prev)"><UIcon name="i-lucide-chevron-left" /></button>
      <span data-test="card-bar-pos">{{ bar.at ?? "–" }} / {{ bar.count }}</span>
      <button type="button" :disabled="!bar.next" :aria-label="t('card.bar.next')" :title="`${t('card.bar.next')} ]`" data-test="card-bar-next" @click="bar.next && emit('tab', bar.next)"><UIcon name="i-lucide-chevron-right" /></button>
    </div>
    <div v-if="$slots.end" class="card-artifact-bar__end"><slot name="end" /></div>
  </nav>
</template>
