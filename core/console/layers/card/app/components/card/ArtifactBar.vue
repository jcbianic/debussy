<script setup lang="ts">
// The bar of the artifacts, in focus (459): the card's course drawn as a band. A tab per artifact, under the stage it belongs to, a dot (and its words) on what waits for the Director's answer, `n / N` with ‹ and ›, and the tab
// open kept in view when the tabs overflow. « Échange » (526) comes first, fixed, outside the strip that scrolls: it is the handler's talk, one click away in focus. What the page alone knows arrives by slots: `lead` (« Parcours ▾ »), `end` (« Revue N », « Déplier »). The stylesheet shows it in focus only (card.css); outside it the frieze is on the screen.
import { type CardDetail, CARD_TALK_TAB } from "../../utils/cards.ts";

const props = defineProps<{ detail: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract">>; tab: string }>();
const emit = defineEmits<{ tab: [tab: string] }>();
const { t } = useI18n();
const bar = computed(() => cardArtifactBar(props.detail, props.tab));
const tabs = useTemplateRef<HTMLElement>("tabs");
/** The open tab, brought into view in the strip: at the mount and when the tab changes. */
const show = () => tabs.value?.querySelector<HTMLElement>("[aria-selected=true]")?.scrollIntoView?.({ inline: "nearest", block: "nearest" });
onMounted(show);
watch(() => props.tab, show, { flush: "post" });
</script>

<template>
  <nav class="card-artifact-bar" :aria-label="t('card.bar.label')" data-test="card-artifact-bar">
    <div class="card-artifact-bar__lead">
      <UButton :label="t('card.tabs.talk')" :title="t('card.tabs.talkTitle')" icon="i-lucide-messages-square" size="xs" color="neutral" variant="outline" data-test="card-bar-talk" @click="emit('tab', CARD_TALK_TAB)" />
      <slot name="lead" />
    </div>
    <div ref="tabs" class="card-artifact-bar__tabs" role="tablist" data-test="card-bar-tabs">
      <template v-for="g in bar.groups" :key="g.stage">
        <span v-if="g.stage" class="card-artifact-bar__stage" role="presentation" data-test="card-bar-stage">{{ g.stage }}</span>
        <button
          v-for="x in g.tabs" :key="x.tab" type="button" role="tab" class="card-artifact-bar__tab" :aria-selected="tab === x.tab" :tabindex="tab === x.tab || (bar.at === null && x.tab === bar.groups[0]?.tabs[0]?.tab) ? 0 : -1"
          :data-test="`card-bar-tab-${x.tab}`" @click="emit('tab', x.tab)"
        >{{ x.label || t("card.tabs.diff") }}<i v-if="x.awaits" class="card-artifact-bar__dot" aria-hidden="true" /><span v-if="x.awaits" class="sr-only" data-test="card-bar-awaits">{{ t("card.bar.awaits") }}</span></button>
      </template>
    </div>
    <div class="card-artifact-bar__pos num" role="group" :aria-label="t('card.bar.position')">
      <button type="button" :disabled="!bar.prev" :aria-label="t('card.bar.prev')" :title="`${t('card.bar.prev')} [`" data-test="card-bar-prev" @click="bar.prev && emit('tab', bar.prev)"><UIcon name="i-lucide-chevron-left" /></button>
      <span data-test="card-bar-pos">{{ bar.at ?? "–" }} / {{ bar.count }}</span>
      <button type="button" :disabled="!bar.next" :aria-label="t('card.bar.next')" :title="`${t('card.bar.next')} ]`" data-test="card-bar-next" @click="bar.next && emit('tab', bar.next)"><UIcon name="i-lucide-chevron-right" /></button>
    </div>
    <div v-if="$slots.end" class="card-artifact-bar__end"><slot name="end" /></div>
  </nav>
</template>
