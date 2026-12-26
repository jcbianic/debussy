<script setup lang="ts">
// The panel beside the day's network (card 671): the lines of the minute, or the node chosen, what it did up to the minute and its page.
import type { DirectorSpeaker } from "~/utils/persona";
import type { JournalLine } from "~/utils/journal";
import type { DayNet } from "../../utils/boardDay";

const props = defineProps<{ net: DayNet; i: number; day: string; director: DirectorSpeaker | null; selected: string | null }>();
const emit = defineEmits<{ select: [id: string | null] }>();
const { t } = useI18n();
const tongue = useTongue();
const { hour } = useFormat();
const KIND = { c: tk("board.network.kind.c"), f: tk("board.network.kind.f"), r: tk("board.network.kind.r"), a: tk("board.network.kind.a"), s: tk("board.network.kind.s"), m: tk("board.network.kind.m") };

const net = computed(() => dayWords(props.net, t));
const pick = computed(() => net.value.nodes.find((n) => n.id === props.selected && n.born <= props.i) ?? null);
const mine = computed(() => net.value.exchanges.filter((e) => (pick.value ? e.i <= props.i && e.path.includes(pick.value.id) : e.i === props.i)));
const byAge = (a: JournalLine, b: JournalLine) => a.at.localeCompare(b.at) || a.id - b.id;
const rows = computed(() => {
  const all = mine.value.flatMap((e) => e.lines.map((l) => ({ l, card: e.path[1]?.startsWith("c:") ? e.path[1] : "", director: !!net.value.nodes.find((n) => n.id === e.path[0])?.director })));
  all.sort((a, b) => byAge(a.l, b.l));
  return pick.value ? all.slice(-60).reverse() : all;
});
const time = (at: string) => hour(at);
const lineCount = (n: number) => `${n} ${t("board.network.facts.lines", n)}`;

const head = computed(() => {
  const n = pick.value;
  const count = mine.value.reduce((v, e) => v + e.n, 0);
  if (!n) return null;
  const cards = new Set(mine.value.flatMap((e) => e.path.filter((p) => p.startsWith("c:")))).size;
  const tool = n.type === "s" || n.type === "m";
  const state = mine.value.flatMap((e) => (e.path[1] === n.id ? e.lines : [])).filter((l) => l.role === "moves").sort(byAge).at(-1)?.state_label;
  const group = net.value.groups.find((g) => g.id === n.group);
  const sub = n.type === "c" ? [group?.name, state, lineCount(count)]
    : tool ? [tongue.value.label(KIND[n.type]), `${count} ${t("board.network.facts.calls", count)}`]
    : [n.type === "a" ? "" : tongue.value.label(KIND[n.type]), lineCount(mine.value.reduce((v, e) => v + e.lines.length, 0)), `${cards} ${t("board.network.facts.cards", cards)}`];
  // who else was in it
  const by = new Map<string, number>();
  if (n.type !== "a") for (const e of mine.value) {
    const agent = e.path[e.kind === "skill" ? 1 : 0]!;
    if (agent !== "*") by.set(agent, (by.get(agent) ?? 0) + e.n);
  }
  return {
    name: n.type === "c" ? `${n.name} · ${n.title}` : n.name, hue: n.director ? "human" : group?.hue, face: dayFace(n, props.director),
    mark: n.type === "c" ? n.name : initialOf(n.name), sub: sub.filter(Boolean).join(" · "), tool,
    who: [...by].sort((a, b) => b[1] - a[1]).map(([id, v]) => ({ id, v, name: net.value.nodes.find((x) => x.id === id)!.name })),
    to: n.type === "c" ? cardPath({ id: Number(n.name) }) : n.type === "a" && n.player && !n.director ? agentPath(n.player) : "",
    open: n.type === "c" ? t("board.network.side.openCard") : t("board.network.side.openAgent"),
  };
});
</script>

<template>
  <section class="day-side" :aria-label="t('board.network.side.label')" @keydown.esc="emit('select', null)">
    <div class="day-side__head">
      <template v-if="head">
        <div class="day-side__pick">
          <img v-if="head.face" class="day-side__face" :src="head.face" alt="">
          <span v-else class="day-side__face" :data-hue="head.hue">{{ head.mark }}</span>
          <div><h2>{{ head.name }}</h2><p>{{ head.sub }}</p></div>
        </div>
        <button type="button" class="day-side__close" data-test="day-close" :aria-label="t('board.network.side.close')" @click="emit('select', null)">✕</button>
        <div v-if="head.who.length" class="day-side__who">
          <button v-for="w in head.who" :key="w.id" type="button" class="day-side__chip" @click="emit('select', w.id)">{{ w.name }} <b>{{ w.v }}</b></button>
        </div>
        <NuxtLink v-if="head.to" class="day-side__open" :to="head.to">{{ head.open }}</NuxtLink>
      </template>
      <p v-else class="day-side__time">
        <b v-if="net.minutes[i]">{{ time(`${day}T${net.minutes[i]}:00Z`) }}</b>
        <span>{{ lineCount(rows.length) }}</span>
      </p>
    </div>
    <ol class="day-side__rows" tabindex="0" :aria-label="t('board.network.side.rows')">
      <li v-for="r in rows" :key="r.l.id" class="day-side__row" data-test="day-row" :data-director="r.director || undefined">
        <span class="day-side__icon"><UIcon :name="journalLineIcon(r.l)" aria-hidden="true" /></span>
        <div>
          <small v-if="head">{{ time(r.l.at) }}</small>
          <b>{{ r.director && r.l.actor_name === r.l.actor ? t("shell.director.name") : r.l.player_name || r.l.actor_name }}</b>
          {{ " " }}<button v-if="r.card" type="button" class="day-side__card" @click="emit('select', r.card)">{{ r.card.slice(2) }}</button>
          {{ journalLineText(r.l, tongue) }}
        </div>
      </li>
      <li v-if="head && !head.tool && !rows.length" class="day-side__row">{{ t("board.network.side.nothing") }}</li>
    </ol>
  </section>
</template>
