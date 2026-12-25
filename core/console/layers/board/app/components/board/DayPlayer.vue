<script setup lang="ts">
// The replay of a day (card 671): play, the timeline with a native range over it, the speed and the way back to the end. Narrow, a line
// over the timeline says the hour and what is looked at.
import type { DayNet } from "../../utils/boardDay";

const props = defineProps<{ net: DayNet; i: number; today: boolean; playing: boolean; speed: number; selected: string | null }>();
const emit = defineEmits<{ toggle: []; seek: [i: number]; speed: [speed: number]; end: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { hour } = useFormat();
const VERB: Record<string, Parameters<typeof tongue.value.label>[0]> = {
  judges: tk("board.network.act.judges"), answers: tk("board.network.act.answers"), says: tk("board.network.act.says"), opens: tk("board.network.act.opens"),
  moves: tk("board.network.act.moves"), asks: tk("board.network.act.asks"), edits: tk("board.network.act.edits"), acts: tk("board.network.act.acts"),
};
const SPEEDS = [1, 2, 4].map((v) => ({ id: String(v), label: `×${v}` }));

const rail = ref<HTMLElement | null>(null);
const width = useWidth(rail);
const net = computed(() => dayWords(props.net, t));
const last = computed(() => net.value.minutes.length - 1);
const track = computed(() => dayTrack(net.value, width.value || 600, (at) => hour(at), props.selected));
const bar = (b: { x: number }, h: number) => (h ? `M${(b.x - track.value.width / 2).toFixed(1)} 40v-${h.toFixed(1)}h${track.value.width.toFixed(1)}v${h.toFixed(1)}z` : "");
const paths = computed(() => ({
  all: track.value.bars.map((b) => bar(b, b.h)).join(""),
  past: track.value.bars.slice(0, props.i + 1).map((b) => bar(b, props.selected ? b.of : b.h)).join(""),
  director: track.value.bars.filter((b) => b.director).map((b) => `M${(b.x - 1.2).toFixed(1)} 41h2.4v3h-2.4z`).join(""),
}));
const time = computed(() => hour(`${net.value.day}T${net.value.minutes[props.i]}:00Z`));
const said = (n: number) => `${n} ${t("board.network.facts.lines", n)}`;
// Calls are no lines: they are counted apart, for the skill or the server chosen.
const total = (of: typeof net.value.exchanges) => of.reduce((v, e) => v + e.n, 0);
const count = computed(() => said(total(net.value.exchanges.filter((e) => e.i === props.i && !isDayCall(e)))));
function done(id: string) {
  const mine = net.value.exchanges.filter((e) => e.i <= props.i && e.path.includes(id));
  if (/^[sm]:/.test(id)) return `${total(mine)} ${t("board.network.facts.calls", total(mine))}`;
  return said(total(mine.filter((e) => !isDayCall(e))));
}
const now = computed(() => {
  const n = net.value.nodes.find((x) => x.id === props.selected && x.born <= props.i);
  if (n) return { name: n.name, what: n.type === "c" ? n.title : done(n.id), director: false };
  const act = dayActing(net.value, props.i);
  if (act) return { name: net.value.nodes.find((x) => x.id === act.id)!.name, what: tongue.value.label(VERB[act.act]!), director: true };
  return { name: "", what: count.value, director: false };
});
const atEnd = computed(() => props.i >= last.value);
const end = computed(() => {
  if (props.today) return atEnd.value ? t("board.network.replay.live") : t("board.network.replay.back");
  return atEnd.value ? t("board.network.replay.over") : t("board.network.replay.end");
});
</script>

<template>
  <div class="day-player" role="group" :aria-label="t('board.network.replay.label')">
    <p class="day-player__now" data-test="day-now" :data-director="now.director || undefined"><b>{{ time }}</b><span><b v-if="now.name">{{ now.name }}</b> {{ now.what }}</span></p>
    <button type="button" class="day-player__play" data-test="day-play" :aria-label="playing ? t('board.network.replay.pause') : t('board.network.replay.play')" @click="emit('toggle')"><UIcon :name="playing ? 'i-lucide-pause' : 'i-lucide-play'" class="icon-m" /></button>
    <div ref="rail" class="day-player__track">
      <svg :viewBox="`0 0 ${width || 600} 58`" aria-hidden="true">
        <path class="day-player__bars" :d="paths.all" />
        <path class="day-player__past" :data-of="selected ? '' : undefined" :d="paths.past" />
        <path class="day-player__director" :d="paths.director" />
        <circle v-for="b in track.bars.filter((x) => x.pr)" :key="b.x" class="day-player__pr" :cx="b.x.toFixed(1)" cy="3" r="1.8" />
        <text v-for="h in track.hours" :key="h.h" :x="Math.max(0, h.x - 1).toFixed(1)" y="56">{{ t("board.network.replay.hour", { h: h.h }) }}</text>
        <line class="day-player__head" :x1="track.x(i)" :x2="track.x(i)" y1="4" y2="42" />
      </svg>
      <input type="range" min="0" :max="last" step="1" :value="i" :aria-label="t('board.network.replay.cursor')" :aria-valuetext="`${time}, ${count}`" @input="emit('seek', Number(($event.target as HTMLInputElement).value))">
    </div>
    <div class="day-player__controls">
      <BaseSegmented :model-value="String(speed)" :options="SPEEDS" :label="t('board.network.replay.speed')" @update:model-value="emit('speed', Number($event))" />
      <button type="button" class="day-player__end" data-test="day-end" :data-on="(today && atEnd) || undefined" @click="emit('end')">{{ end }}</button>
    </div>
  </div>
</template>
