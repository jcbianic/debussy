<script setup lang="ts">
// The frieze under the star: the card from its creation to now, a trait per message, a small square per deposit, a numbered ring per entry (at the colour of its role,
// stacked when they touch), a cursor the keyboard reaches, and ▶ Rejouer / ❚❚ Pause / ▶ Lire that runs the whole card in 22 s. It holds only
// the time of the cursor in `at` (ms; null: the card as it is now) and says it with `update:at`: the page reads the card at that time. Its
// clock is a frame loop kept here, in the drawing; it stops when the card is reached or the cursor is held.
import type { CardRelationsRead } from "../../utils/cardRelations";

const DURATION = 22000, STEPS = 1000;
const props = defineProps<{ relations: CardRelationsRead; at: number | null; end: number }>();
const emit = defineEmits<{ "update:at": [at: number | null] }>();

const frieze = computed(() => cardFrieze(props.relations, props.end));
const time = computed(() => props.at ?? props.end);
const live = computed(() => props.at === null);
const entered = computed(() => frieze.value.ticks.filter((t) => t.at <= time.value).length);
const { t } = useI18n();
const { zone } = useFormat();
const clock = computed(() => cardClock(time.value, zone.value));
const place = (t: number) => `${Math.max(0, Math.min(100, ((t - frieze.value.start) / Math.max(1, props.end - frieze.value.start)) * 100)).toFixed(2)}%`;

const playing = ref(false);
let frame = 0;
const stop = () => { if (frame) cancelAnimationFrame(frame); frame = 0; playing.value = false; };
function play() {
  if (playing.value) return stop();
  const { start } = frieze.value, span = props.end - start, from = live.value ? start : time.value;
  let origin: number | null = null;
  playing.value = true;
  const step = (now: number) => {
    origin ??= now;
    const t = from + ((now - origin) / DURATION) * span;
    if (t >= props.end) { stop(); emit("update:at", null); return; }
    emit("update:at", t);
    frame = requestAnimationFrame(step);
  };
  frame = requestAnimationFrame(step);
}
function cursor(e: Event) {
  stop();
  const v = Number((e.target as HTMLInputElement).value);
  emit("update:at", v >= STEPS ? null : frieze.value.start + (v / STEPS) * (props.end - frieze.value.start));
}
onBeforeUnmount(stop);
</script>

<template>
  <div class="card-rel__frieze" data-test="replay">
    <button type="button" data-test="replay-play" @click="play">{{ playing ? t("card.relations.pause") : live ? t("card.relations.replay") : t("card.relations.play") }}</button>
    <div class="card-rel__track">
      <div class="card-rel__rail" />
      <i v-for="(x, i) in frieze.marks" :key="i" class="card-rel__msg" :data-tone="x.lateral ? 'warn' : undefined" :style="{ left: `${x.x.toFixed(2)}%` }" data-test="replay-msg" />
      <i
        v-for="(d, i) in frieze.deposits" :key="`d${i}`" class="card-rel__dep" :data-hue="d.hue" :data-future="d.at > time || undefined" :title="`${d.title} · ${cardClock(d.at, zone)}`"
        :style="{ left: `${d.x.toFixed(2)}%` }" data-test="replay-deposit"
      />
      <span
        v-for="tick in frieze.ticks" :key="tick.key" class="card-rel__tick" :data-hue="tick.hue" :data-future="tick.at > time || undefined" :title="`${tick.name} · ${cardClock(tick.at, zone)}`"
        :style="{ left: `calc(${tick.x.toFixed(2)}% + ${tick.row * 17}px)` }" data-test="replay-tick"
      >{{ tick.n }}</span>
      <div class="card-rel__now" :style="{ left: place(time) }" />
      <input
        class="card-rel__cursor" type="range" min="0" :max="STEPS" :value="Math.round(((time - frieze.start) / Math.max(1, end - frieze.start)) * STEPS)" :aria-label="t('card.relations.cursor')"
        :aria-valuetext="`${clock}, ${live ? t('card.relations.snapshot') : t('card.relations.playback')}`" data-test="replay-cursor" @input="cursor"
      >
      <div class="card-rel__ends"><span>{{ cardClock(frieze.start, zone) }}</span><span>{{ cardClock(end, zone) }}</span></div>
    </div>
    <output class="card-rel__time" data-test="replay-time"><b>{{ clock }}</b> <small>· {{ live ? t("card.relations.snapshot") : t("card.relations.playback") }} · {{ t("card.relations.agentsEntered", { entered, total: frieze.ticks.length }) }}</small></output>
  </div>
</template>
