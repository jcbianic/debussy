<script setup lang="ts">
// The keys of the walk through the captures, opened from the bar's list button (in a popover, a sheet at the foot of the screen under 640 px, by the CSS alone):
// each numbered, with its name, « appraised / configs » and a dot per config (its mark, dashed when it waits). From 9 keys on a field filters them, by name (accents
// and case ignored) or the start of the number. ↑ ↓ move the choice, Enter opens it (`go`, with the place of the key's reference config), Escape asks to close
// (`close`: the bar gives the focus back to its button). The current key is `aria-current`. Presenter; the rules are `cardCaptureKeyMatches`.
import type { CardCaptureKeyRow } from "../../utils/cardCaptures";
const { t } = useI18n();
const props = defineProps<{ keys: readonly CardCaptureKeyRow[]; current: string }>();
const emit = defineEmits<{ go: [pos: number]; close: [] }>();
const FILTER_FROM = 9;
const q = ref("");
const matches = computed(() => cardCaptureKeyMatches(props.keys, q.value));
const active = ref(Math.max(0, props.keys.findIndex((k) => k.key === props.current)));
const total = computed(() => props.keys.reduce((n, k) => n + k.configs, 0));
const root = ref<HTMLElement | null>(null);
watch(q, () => { active.value = 0; });
function settle() {
  nextTick(() => {
    const row = root.value?.querySelector<HTMLElement>("[data-active]");
    row?.scrollIntoView?.({ block: "nearest" });
    if (!root.value?.querySelector("[data-test=card-keys-filter]")) row?.focus?.();
  });
}
onMounted(() => {
  const field = root.value?.querySelector<HTMLElement>("[data-test=card-keys-filter]");
  if (field) field.focus(); else settle();
});
function onKey(e: KeyboardEvent) {
  const n = matches.value.length;
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    if (n) active.value = (active.value + (e.key === "ArrowDown" ? 1 : -1) + n) % n;
    settle();
  } else if (e.key === "Enter") {
    const k = matches.value[active.value];
    if (!k) return;
    e.preventDefault();
    emit("go", k.pos);
  } else if (e.key === "Escape") {
    e.preventDefault();
    emit("close");
  }
}
const done = (k: CardCaptureKeyRow) => t("card.captures.keysDone", { a: k.appraised, n: k.configs });
</script>

<template>
  <div ref="root" class="card-keys" role="dialog" :aria-label="t('card.captures.keysList')" data-test="card-keys" @keydown="onKey">
    <div class="card-keys__head">
      <div class="card-keys__title"><h3>{{ t("card.captures.keysTitle") }}</h3><small class="num">{{ t("card.captures.keysCount", { n: keys.length, c: total }) }}</small></div>
      <UInput v-if="keys.length >= FILTER_FROM" v-model="q" icon="i-lucide-search" size="sm" autocomplete="off" :placeholder="t('card.captures.keysFilter')" :aria-label="t('card.captures.keysFilter')" data-test="card-keys-filter" />
    </div>
    <ol class="card-keys__rows">
      <li v-for="(k, i) in matches" :key="k.key">
        <button type="button" class="card-keys__row" :data-active="i === active || undefined" :aria-current="k.key === current ? 'true' : undefined" :data-test="`card-keys-row-${k.key}`" @click="emit('go', k.pos)">
          <span class="card-keys__n num">{{ k.n }}</span><span class="card-keys__name">{{ k.label }}</span><span class="card-keys__count num" :data-done="k.appraised === k.configs || undefined" :title="done(k)">{{ k.appraised }}/{{ k.configs }}</span>
          <span class="card-keys__dots"><i v-for="(s, c) in k.states" :key="c" :data-mark="s.mark || undefined" :data-pending="s.pending || s.note || undefined" /></span>
        </button>
      </li>
      <li v-if="!matches.length" class="card-keys__none" data-test="card-keys-none">{{ t("card.captures.keysNone", { q: q.trim() }) }}</li>
    </ol>
    <p class="card-keys__foot"><kbd>↑</kbd><kbd>↓</kbd> {{ t("card.captures.keysChoose") }} · <kbd>↵</kbd> {{ t("card.captures.keysOpen") }} · <kbd>{{ t("card.captures.keysEscape") }}</kbd> {{ t("card.captures.keysClose") }}</p>
  </div>
</template>
