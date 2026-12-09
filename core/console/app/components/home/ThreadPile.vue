<script setup lang="ts">
// The arrows of the panel that reads a thread: ↑ « n / N » ↓, in its head (the `nav` slot of the session layer's panel). It decides nothing: it emits the step (±1) and the layout moves the pile. A polite live region says
// the thread shown, for a screen reader; a button that has the focus and is disabled by the step it made hands the focus to the other. Presenter: the layout holds the pile (`useThreadPile`).
import type { PilePlace } from "~/utils/threadPile";

const props = defineProps<{ place: PilePlace; title: string; keys?: { prev: readonly string[]; next: readonly string[] } }>();
defineEmits<{ step: [by: 1 | -1] }>();
const { t } = useI18n();
const root = ref<HTMLElement | null>(null);
const button = (which: "prev" | "next") => root.value?.querySelector<HTMLButtonElement>(`[data-act=pile-${which}]`);
const held = ref<"prev" | "next" | null>(null);   // the button that has the focus
const leaving = (e: FocusEvent) => { if (e.relatedTarget && !(e.currentTarget as HTMLElement).contains(e.relatedTarget as Node)) held.value = null; };
const grew = ref(false);   // N just grew (an arrival): flagged for a moment
let fade: ReturnType<typeof setTimeout> | undefined;
watch(() => props.place.of, (now, before) => {
  clearTimeout(fade);
  grew.value = now > before;
  if (grew.value) fade = setTimeout(() => { grew.value = false; }, 2500);
});
onBeforeUnmount(() => clearTimeout(fade));
watch(() => [props.place.prev, props.place.next], () => {
  if (held.value === "prev" && !props.place.prev) button('next')?.focus();
  else if (held.value === "next" && !props.place.next) button('prev')?.focus();
}, { flush: "post" });
</script>

<template>
  <div ref="root" class="pile" role="group" :aria-label="t('shell.home.threads.pile.label')" @focusout="leaving">
    <UTooltip :text="t('shell.home.threads.pile.prev')" :kbds="kbds(keys?.prev[0])" :disabled="!keys?.prev.length">
      <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-chevron-up" :disabled="!place.prev" :aria-label="t('shell.home.threads.pile.prev')"
               data-act="pile-prev" @focus="held = 'prev'" @click="$emit('step', -1)" />
    </UTooltip>
    <span class="pile__at num" :class="{ 'pile__at--grew': grew }" data-test="pile-at">{{ t('shell.home.threads.pile.at', { at: place.at, of: place.of }) }}</span>
    <UTooltip :text="t('shell.home.threads.pile.next')" :kbds="kbds(keys?.next[0])" :disabled="!keys?.next.length">
      <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-chevron-down" :disabled="!place.next" :aria-label="t('shell.home.threads.pile.next')"
               data-act="pile-next" @focus="held = 'next'" @click="$emit('step', 1)" />
    </UTooltip>
    <span class="sr-only" aria-live="polite">{{ t('shell.home.threads.pile.said', { at: place.at, of: place.of, title }) }}</span>
  </div>
</template>
