<script setup lang="ts">
// A card's relations as a star: the handler at the centre, the Director on top, the delegations on the right in the order they came
// in (the brick's `relations`; the layout is `cardRelationsLayout`). A click on a bubble or a line asks for that exchange (`select`), a
// click on the centre is named too (the dashboard takes it as letting go). A double-click or Enter on a delegation asks to make it the centre
// (`recentre`); Shift+click or Shift+Enter on a bubble asks to join its conversation (`join`, the session of its latest run: nothing for the Director or a party with no run, and no choice nor centre either); a click on the breadcrumb recentres too; Backspace, Alt+← and Escape (when nothing is chosen) ask to go one step up (`up`), Escape
// first closes the joined conversation (`joined`, whose bubble is marked `data-joined`), then lets go of a choice. The keys are caught on the graph while the focus is in it, none on the page (ADR 0031). It draws what it is
// given and reads nothing: the page reads, the dashboard holds the choice, the centre and the panel. Nothing moves for good: the active one has a fixed ring and a dashed line, and rings three times when it starts.
// The centre has four rings on the circle, Artefacts (8 o'clock), MCP (9), Tools (10) and Skills (11); every delegation (and the owner on top) has small ones outside the star, at equal angles around it, placed once by the layout (`placeRings` in cardRings.ts: Artefacts always shown, the three instruments when it is chosen; the text of each ring is where the layout says, `ring.label`); the label of the chosen one moves inside the star, on a ground. A click
// unfolds one (`unfold`, one at a time), its pills come in a column on the left (`pill` asks for one); Escape goes by notches: the pill, the ring, the
// chosen agent, then up. What the rings hold (`instruments`, by party) is read by the page, after the agents are drawn.
// Artefacts on the circle at 8 o'clock (a delegate's: with its own, outside the star; a ring that is no instrument: it reads the relations): each deposit sends a dot from the bubble to its
// ring, then the number goes up; a click on its pills asks for the type's tab (`artifact`).
// The replay: given the card as it stood at `at` (ms), the bubbles slide to their place when the arc closes and a newcomer grows from nothing;
// each run begun between two times sends a spark from who set it off and a wave from its bubble. All of that is brief and stops by itself:
// the frame loop runs only while something moves. Under `reduced` (the system's, unless asked) nothing slides: a fixed ring marks the run.
import type { CardInstrumentsRead, CardRelationsRead, CardRingOpen, CardRingKind } from "../../utils/cardRelations";

const props = withDefaults(defineProps<{ relations: CardRelationsRead; centre: string; selected: string | null; joined?: string | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>; open?: CardRingOpen | null; pill?: string | null; at?: number | null; reduced?: boolean }>(), { reduced: undefined, joined: null, at: null, instruments: undefined, open: null, pill: null });
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const emit = defineEmits<{ select: [key: string | null]; recentre: [key: string]; up: []; unfold: [ring: CardRingOpen | null]; pill: [id: string | null]; artifact: [type: string]; join: [key: string | null] }>();

const stage = ref<HTMLElement | null>(null);
const width = ref(0);
let sizer: ResizeObserver | undefined;
watch(stage, (e) => {
  sizer?.disconnect();
  if (!e) return;
  sizer = new ResizeObserver(([entry]) => { if (entry) width.value = Math.round(entry.contentRect.width); });
  sizer.observe(e);
}, { flush: "post" });
onBeforeUnmount(() => sizer?.disconnect());

const layout = computed(() => cardRelationsLayout(props.relations, props.centre, width.value, props.selected, tongue.value));

// ---- the glide and the signs: every bubble and line has a shown pose that follows its target; a frame runs only while one is not there.
const calm = computed(() => props.reduced ?? (typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches));
type Pose = Record<string, number>;
const targets = computed(() => {
  const o: Record<string, Pose> = {};
  for (const n of layout.value.nodes) o[`n:${n.key}`] = { x: n.x, y: n.y, r: n.r };
  for (const e of layout.value.edges) o[`e:${e.key}`] = { x1: e.x1, y1: e.y1, x2: e.x2, y2: e.y2 };
  return o;
});
interface Sign { key: string; from: string; t0: number | null; deposit?: boolean }
const pose = shallowRef<Record<string, Pose>>({});
const signs = ref<Sign[]>([]);
const clock = ref(0);
let ready = false, frame = 0, last = 0, centreBefore = props.centre, widthBefore = width.value;
// A face that does not load gives way to the glyph: those that failed, by their URL. An error before the page is alive is lost, so each face drawn is probed once mounted.
const failed = reactive(new Set<string>());
onMounted(() => { ready = true; for (const b of bubbles.value) if (b.face) probeFace(b.face, () => failed.add(b.face)); });
const SPARK = 650, SIGN_LIFE = 1500, FLASH = 1200;
function kick() { if (!frame && !calm.value) frame = requestAnimationFrame(tick); }
function tick(now: number) {
  frame = 0;
  const k = 1 - Math.exp(-Math.min(50, last ? now - last : 16) / 85);
  const next: Record<string, Pose> = {};
  let busy = false;
  for (const [key, goal] of Object.entries(targets.value)) { const s = cardGlideStep(pose.value[key] ?? goal, goal, k); next[key] = s.next; busy ||= s.busy; }
  pose.value = next;
  clock.value = now;
  signs.value = signs.value.map((f) => (f.t0 === null ? { ...f, t0: now } : f)).filter((f) => now - f.t0! <= SIGN_LIFE);
  if (busy || signs.value.length) frame = requestAnimationFrame(tick); else last = 0;
}
// A newcomer starts from nothing (a line from its own foot); a change of centre or of width, or reduced motion, lands at once.
watch(targets, (goal) => {
  const snap = calm.value || !ready || props.centre !== centreBefore || width.value !== widthBefore;
  centreBefore = props.centre; widthBefore = width.value;
  if (snap) { pose.value = goal; return; }
  const born = (key: string, g: Pose): Pose => (key.startsWith("n:") ? { ...g, r: 0 } : { ...g, x2: g.x1!, y2: g.y1! });
  pose.value = Object.fromEntries(Object.entries(goal).map(([key, g]) => [key, pose.value[key] ?? born(key, g)]));
  kick();
}, { immediate: true });
// Each run begun between two times (the cursor going forward) is announced: a spark from who set it off, then a wave from the bubble.
watch(() => props.at, (now, before) => {
  if (now === null || before === null || now <= before) return;
  const made = cardActivations(props.relations, before, now).slice(-6).map((a): Sign => ({ key: a.key, from: a.by, t0: null }));
  if (!made.length) return;
  signs.value = [...signs.value, ...made];
  if (!calm.value) return kick();
  setTimeout(() => { signs.value = signs.value.filter((f) => !made.includes(f)); }, FLASH);
});
// Each deposit made is announced: a dot from the bubble to its Artefacts ring, then the ring's number goes up (it waits for the dot). Live: the deposits
// that appear between two readings (the first reading plays none); replay: those the cursor crosses going forward. Under `reduced`, the ring flashes.
const announce = (found: { key: string }[]) => {
  if (!found.length) return;
  const made = found.slice(-6).map((d): Sign => ({ key: d.key, from: d.key, t0: null, deposit: true }));
  signs.value = [...signs.value, ...made];
  if (!calm.value) return kick();
  setTimeout(() => { signs.value = signs.value.filter((f) => !made.includes(f)); }, FLASH);
};
let seen: Set<string> | null = null;   // the deposits of the last live reading
watch(() => [props.relations, props.at] as const, ([r, at]) => {
  if (at !== null) { seen = null; return; }
  const ids = r.messages.filter((m) => m.kind === "deposit").map((m) => m.id), before = seen;
  seen = new Set(ids);
  if (before) announce(r.messages.filter((m) => m.kind === "deposit" && !before.has(m.id)).map((m) => ({ key: m.sender })));
}, { immediate: true });
watch(() => props.at, (now, before) => {
  if (now === null || before === null || now <= before) return;
  announce(cardDeposits(props.relations, before, now));
});
onBeforeUnmount(() => { if (frame) cancelAnimationFrame(frame); });
const nameOf = (key: string) => props.relations.parties.find((p) => p.key === key)?.name ?? "";
const word = (kind: CardRingKind) => ({ tools: t("card.relations.toolsWord"), skills: t("card.relations.skillsWord"), mcp: t("card.relations.mcpWord"), artifacts: t("card.relations.artifactsWord") })[kind];
const instrumentsOf = (kind: CardRingKind, name: string) => (kind === "tools" ? t("card.relations.toolsOf", { name }) : kind === "skills" ? t("card.relations.skillsOf", { name }) : kind === "mcp" ? t("card.relations.mcpOf", { name }) : t("card.relations.artifactsOf", { name }));
const ICON: Record<string, string> = {
  tools: "M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z",
  skills: "M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z",
  agent: "M12 8V4H8M4 8h16v12H4zM2 14h2M20 14h2M15 13v2M9 13v2",
  mcp: "M12 22v-5M9 8V2M15 8V2M18 8v5a6 6 0 0 1-12 0V8z",
  artifacts: "M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7zM14 2v4a2 2 0 0 0 2 2h4M8 13h8M8 17h5",
};
const total = (r: CardInstrumentsRead | undefined, k: "tools" | "skills" | "mcp") => (r ? k === "mcp" ? r.connectors.reduce((n, x) => n + x.calls, 0) : (k === "tools" ? r.tools : r.skills).reduce((n, x) => n + x.uses, 0) : 0);
/** Deposits whose dot has not landed yet, by party: the ring's number waits for them. */
const flying = (who: string) => signs.value.filter((f) => f.deposit && f.key === who && !calm.value && (f.t0 === null || clock.value - f.t0 < SPARK)).length;
const partyOf = (who: string) => props.relations.parties.find((p) => p.key === who);
const deposited = (who: string) => (partyOf(who)?.artifacts ?? []).reduce((n, a) => n + a.deposits.length, 0);
const rings = computed(() => layout.value.rings.map((g) => {
  if (g.kind === "artifacts") {
    const p = partyOf(g.who), shown = Math.max(0, deposited(g.who) - flying(g.who)), isOpen = props.open?.who === g.who && props.open.kind === "artifacts", title = instrumentsOf("artifacts", nameOf(g.who));
    const summary = p && shown ? cardArtifactsSummary(p, tongue.value, shown) : t("card.relations.none");   // the number waits for the dot
    return { ...g, read: undefined, summary, isOpen, count: shown ? String(shown) : t("card.relations.none"), title, aria: t("card.relations.ringAria", { title, summary, action: isOpen ? t("card.relations.fold") : t("card.relations.unfold") }), empty: !deposited(g.who), unread: false, bad: false };
  }
  const read = props.instruments?.[g.who], summary = cardInstrumentsSummary(read, g.kind, tongue.value, props.at !== null), isOpen = props.open?.who === g.who && props.open.kind === g.kind;
  const unread = g.kind === "mcp" && read?.mcp === "unreadable", none = g.kind === "mcp" && read?.mcp === "none";
  const count = unread ? "?" : none ? "—" : !total(read, g.kind) ? (read ? t("card.relations.none") : "…") : String(total(read, g.kind));   // what a small ring says; not `mini`, which is the ring's own flag
  const bad = g.kind === "mcp" && !!read?.connectors.some((c) => c.failing) && read.mcp === "used" && !read.servers_of_board && !(props.at !== null && !read.mcp_timed);
  const title = instrumentsOf(g.kind, nameOf(g.who));
  return { ...g, read, summary, isOpen, count, title, aria: t("card.relations.ringAria", { title, summary, action: isOpen ? t("card.relations.fold") : t("card.relations.unfold") }), empty: !!read && !total(read, g.kind), unread, bad };
}));
const openRead = computed(() => (props.open ? props.instruments?.[props.open.who] : undefined));
const tray = computed(() => {
  const o = props.open ?? null, mine = o?.kind === "artifacts" ? partyOf(o.who) : undefined;
  const found = mine ? cardArtifactRows(mine) : [];
  const gap = !o ? "" : o.kind === "artifacts" ? (found.length ? "" : t("card.relations.noDeposit")) : cardInstrumentsEmpty(openRead.value, o.kind, nameOf(o.who), tongue.value);
  const rows = gap ? [{ id: "empty", label: gap, n: 0, frac: 0, sub: false, empty: true }] : o ? (o.kind === "artifacts" ? found : cardInstrumentRows(openRead.value, o.kind, tongue.value)) : [];
  return cardRelationsTray(layout.value, o, rows, o ? instrumentsOf(o.kind, nameOf(o.who)).toUpperCase() : "");
});
const viewBox = computed(() => {
  const [x, y, w, h] = layout.value.viewBox;
  return [x, y, w, Math.max(h, tray.value.bottom + 22 - y)].map((v) => v.toFixed(1)).join(" ");
});
const unfold = (g: { who: string; kind: CardRingKind; isOpen: boolean }) => emit("unfold", g.isOpen ? null : { who: g.who, kind: g.kind });
const onRingKey = (e: KeyboardEvent, g: { who: string; kind: CardRingKind; isOpen: boolean }) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); unfold(g); } };
const askPill = (id: string) => (id.startsWith("art:") ? emit("artifact", id.slice(4)) : emit("pill", props.pill === id ? null : id));
const onPillKey = (e: KeyboardEvent, id: string) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); askPill(id); } };
const parties = computed(() => new Map(props.relations.parties.map((p) => [p.key, p])));
const hues = computed(() => cardHues(props.relations));   // the card's colours, the same as the Tree's
const bubbles = computed(() => layout.value.nodes.flatMap((target, i) => {
  const p = parties.value.get(target.key);
  if (!p) return [];
  const n = { ...target, ...pose.value[`n:${target.key}`] };
  const full = cardRelationsLabel(props.relations, props.centre, n.key, zone.value, tongue.value);
  const state = cardPartyState(p), mark = cardPartyMark(p, tongue.value), d = n.r * 0.74;
  return [{
    ...n, i, p, hue: cardPartyHue(p, hues.value), state, mark, d, face: p.has_face && p.agent ? agentFaceUrl(p.agent) : "",
    lines: full.slice(0, n.label.lines), aria: cardRelationsAria(props.relations, props.centre, n.key, tongue.value),
    badge: cardPartyBadge(p, tongue.value), ghosts: Math.max(0, Math.min(2, (p.missions ?? []).length - 1)),
    tip: [...full, [cardPartyPost(p, tongue.value), p.kind === "steward" ? t("card.relations.outOfCost") : ""].filter(Boolean), [cardPartyBadge(p, tongue.value)].filter(Boolean), [cardAlsoNote(props.relations, p, tongue.value)].filter(Boolean), [CARD_STATE_WORD[state] ? tongue.value.label(CARD_STATE_WORD[state]!) : ""].filter(Boolean)].flat().join("\n"),
    dim: props.selected !== null && props.selected !== props.centre && n.key !== props.centre && n.key !== props.selected,
  }];
}));
const edges = computed(() => layout.value.edges.map((target) => ({ ...target, ...pose.value[`e:${target.key}`] })).map((e) => ({ ...e, hue: cardPartyHue(parties.value.get(e.key), hues.value), dim: props.selected !== null && props.selected !== props.centre && e.key !== props.selected })));
/** The signs now drawn: the spark on its way, then the waves (or, still, one fixed ring), at the pose of the bubbles. */
const marks = computed(() => {
  const at = new Map(bubbles.value.map((b) => [b.key, b])), out: { id: string; cls: string; x: number; y: number; r: number; o?: number; test?: string; hue?: string }[] = [];
  signs.value.forEach((f, i) => {
    const n = at.get(f.key);
    if (!n) return;
    if (f.deposit) {
      const g = layout.value.rings.find((x) => x.who === f.key && x.kind === "artifacts");
      if (!g) return;
      if (calm.value) return void out.push({ id: `${i}d`, cls: "card-rel__flash", x: g.x, y: g.y, r: g.r + 5, test: "relations-deposit-flash", hue: n.hue });
      const age = f.t0 === null ? 0 : clock.value - f.t0, ease = (t: number) => 1 - (1 - t) ** 3, q = Math.min(1, age / SPARK);
      if (age < SPARK) { const x = n.x + (g.x - n.x) * ease(q), y = n.y + (g.y - n.y) * ease(q); out.push({ id: `${i}dt`, cls: "card-rel__dot-trail", x, y, r: 10, hue: n.hue }, { id: `${i}dd`, cls: "card-rel__dot", x, y, r: 5, test: "relations-deposit", hue: n.hue }); }
      const w = (age - SPARK + 120) / 800;
      for (const d of [0, 0.28]) if (w - d > 0 && w - d < 1) out.push({ id: `${i}dw${d}`, cls: "card-rel__wave", x: g.x, y: g.y, r: g.r + 3 + 26 * ease(w - d), o: 1 - (w - d), hue: n.hue });
      return;
    }
    if (calm.value) return void out.push({ id: `${i}f`, cls: "card-rel__flash", x: n.x, y: n.y, r: n.r + 7, test: "relations-flash" });
    const age = f.t0 === null ? 0 : clock.value - f.t0, src = f.from ? at.get(f.from) : undefined, travel = src ? SPARK : 0, ease = (t: number) => 1 - (1 - t) ** 3;
    if (src && age < travel) {
      const q = ease(age / travel), x = src.x + (n.x - src.x) * q, y = src.y + (n.y - src.y) * q;
      out.push({ id: `${i}t`, cls: "card-rel__spark-trail", x, y, r: 9 }, { id: `${i}s`, cls: "card-rel__spark", x, y, r: 4.5, test: "relations-spark" });
    }
    const q = (age - travel + 120) / 800;
    for (const d of [0, 0.28]) if (q - d > 0 && q - d < 1) out.push({ id: `${i}w${d}`, cls: "card-rel__wave", x: n.x, y: n.y, r: n.r + 3 + 34 * ease(q - d), o: 1 - (q - d) });
  });
  return out;
});
const trail = computed(() => cardRelationsTrail(props.relations, props.centre));
const note = computed(() => cardRelationsNote(props.relations, props.centre, tongue.value));
const legend = computed(() => cardRelationsLegend(props.relations, props.centre, tongue.value));

const ask = (key: string | null) => emit("select", key);
/** The Director and the centre itself are not taken to the centre. */
const recentre = (key: string) => { if (key !== DIRECTOR && key !== props.centre) emit("recentre", key); };
/** Shift+click or Shift+Enter: the conversation of the party, when it has a session. */
const join = (key: string) => { if (cardPartySession(props.relations, key)) emit("join", key); };
const onClick = (e: MouseEvent, key: string) => (e.shiftKey ? join(key) : ask(key));
const onKey = (e: KeyboardEvent, key: string) => {
  if (e.key === "Enter" && e.shiftKey) { e.preventDefault(); join(key); }
  else if (e.key === " ") { e.preventDefault(); ask(key); }
  else if (e.key === "Enter") { e.preventDefault(); recentre(key); }
};
const onGraphKey = (e: KeyboardEvent) => {
  if (e.key === "Escape") { if (props.joined) emit("join", null); else if (props.pill) emit("pill", null); else if (props.open) emit("unfold", null); else if (props.selected !== null) ask(null); else emit("up"); }
  else if (e.key === "Backspace" || (e.key === "ArrowLeft" && e.altKey)) { e.preventDefault(); emit("up"); }
};
/** Shift+mousedown on a bubble would extend a text selection over the figure: it is refused. */
const onMouseDown = (e: MouseEvent) => { if (e.shiftKey) e.preventDefault(); };
// The focus goes back to the bubble of the party whose conversation was closed, when it was here or nowhere.
watch(() => props.joined, async (now, before) => {
  if (now !== null || !before) return;
  const mine = (stage.value?.closest(".card-rel") ?? stage.value)?.contains(document.activeElement) || document.activeElement === document.body;
  await nextTick();
  if (mine) stage.value?.querySelector<SVGElement>(`.card-rel__node[data-key="${CSS.escape(before)}"]`)?.focus({ preventScroll: true });
}, { flush: "pre" });
// The focus follows the centre when the move came from here (a gesture on the graph, the breadcrumb, the panel's button).
watch(() => props.centre, async () => {
  const mine = (stage.value?.closest(".card-rel") ?? stage.value)?.contains(document.activeElement) || document.activeElement === document.body;
  await nextTick();
  if (mine) stage.value?.querySelector<SVGElement>("[data-center]")?.focus({ preventScroll: true });
}, { flush: "pre" });
const y = (side: string, n: number, i: number, running: boolean) =>
  side === "below" ? n + (running ? 22 : 15) + i * 14 : side === "top" ? -n - 10 - (2 - i) * 14 : n + 20 + i * 15;
</script>

<template>
  <div class="card-rel__stage" data-test="relations" :data-compact="layout.compact || undefined">
    <div class="card-rel__bar">
      <nav :aria-label="t('card.relations.crumbs')">
        <ol class="card-rel__crumbs" data-test="relations-crumbs">
          <li v-for="(p, i) in trail" :key="p.key">
            <span v-if="i === trail.length - 1" aria-current="location">{{ p.name }}<small v-if="cardPartyPersona(p)"> {{ cardPartyPersona(p) }}</small></span>
            <button v-else type="button" data-test="relations-crumb" :data-key="p.key" @click="recentre(p.key)">{{ p.name }}</button>
          </li>
        </ol>
      </nav>
      <i18n-t keypath="card.relations.keys" tag="span" class="card-rel__keys">
        <template #click><kbd>{{ t("card.relations.keyClick") }}</kbd></template><template #double><kbd>{{ t("card.relations.keyDouble") }}</kbd></template>
        <template #enter><kbd>{{ t("card.relations.keyEnter") }}</kbd></template><template #back><kbd>⌫</kbd></template><template #escape><kbd>{{ t("card.relations.keyEscape") }}</kbd></template><template #shift><kbd>{{ t("card.relations.keyShift") }}</kbd></template>
      </i18n-t>
    </div>
    <div ref="stage" class="card-rel__sizer">
      <svg class="card-rel__svg" :viewBox="viewBox" role="group" :aria-label="t('card.relations.graph')" @keydown="onGraphKey">
        <circle class="card-rel__guide" cx="0" cy="0" :r="layout.radius" aria-hidden="true" data-test="relations-guide" />
        <g
          v-for="e in edges" :key="`e-${e.key}`" class="card-rel__edge" :data-key="e.key" :data-hue="e.hue" :data-live="e.live || undefined"
          :data-selected="e.key === selected || undefined" :data-dim="e.dim || undefined" :data-lateral="e.lateral || undefined" data-test="relations-edge" @click="ask(e.key)"
        >
          <line class="card-rel__line" :x1="e.x1" :y1="e.y1" :x2="e.x2" :y2="e.y2" :stroke-width="e.width + (e.key === selected ? 1.5 : 0)" />
          <line class="card-rel__hit" :x1="e.x1" :y1="e.y1" :x2="e.x2" :y2="e.y2" />
          <g v-if="e.tag" class="card-rel__offhandler" :data-post="e.tag.kind === 'post' || undefined" :transform="`translate(${e.tag.x.toFixed(1)} ${e.tag.y.toFixed(1)})`" :data-test="e.tag.kind === 'post' ? 'relations-post' : 'relations-offhandler'"><title>{{ e.tag.full }}</title><rect :x="-e.tag.w / 2" y="-9" :width="e.tag.w" height="18" rx="9" /><text>{{ e.tag.text }}</text></g>
        </g>
        <g
          v-for="g in rings" :key="`${g.who}-${g.kind}`" class="card-rel__ring" :data-who="g.who" :data-kind="g.kind" :data-mini="g.mini || undefined" :data-empty="g.empty || undefined" :data-unread="g.unread || undefined"
          :data-open="g.isOpen || undefined" tabindex="0" role="button" :aria-expanded="g.isOpen" :aria-label="g.aria" :transform="`translate(${g.x.toFixed(1)} ${g.y.toFixed(1)})`"
          data-test="relations-ring" @click="unfold(g)" @keydown="onRingKey($event, g)"
        >
          <title>{{ g.title }} : {{ g.summary }}</title>
          <g class="card-rel__pop">
            <circle :r="g.r" />
            <path :d="ICON[g.kind]" :transform="`translate(${-g.r * 0.4} ${-g.r * 0.4}) scale(${(g.r * 0.8) / 24})`" />
            <text v-if="g.mini" class="card-rel__mlbl" :text-anchor="g.label.anchor" :x="g.label.dx.toFixed(1)" :y="g.label.dy.toFixed(1)">{{ layout.compact ? "" : word(g.kind) }}<tspan class="card-rel__l3" :dx="layout.compact ? 0 : 4" :data-tone="g.bad ? 'bad' : undefined">{{ g.count }}</tspan> {{ g.isOpen ? "▾" : "▸" }}</text>
            <template v-else>
              <text class="card-rel__l1" :text-anchor="g.label.anchor" :x="g.label.dx" :y="g.label.dy">{{ word(g.kind) }} {{ g.isOpen ? "▾" : "▸" }}</text>
              <text v-if="!layout.compact" class="card-rel__l3" :text-anchor="g.label.anchor" :x="g.label.dx" :y="g.label.dy + 15" :data-tone="g.bad ? 'bad' : undefined">{{ g.summary }}</text>
            </template>
          </g>
        </g>
        <template v-if="open">
          <text class="card-rel__colhead" :x="tray.head.x" :y="tray.head.y" data-test="relations-colhead">{{ tray.head.label }}</text>
          <template v-for="row in tray.rows" :key="row.id">
            <g v-if="row.empty" class="card-rel__row" data-empty data-test="relations-pill-empty-row">
              <rect class="card-rel__pill" :x="row.x" :y="row.y - 14" :width="row.w" height="28" rx="14" />
              <text :x="row.x + 12" :y="row.y" data-test="relations-pill-empty">{{ row.label }}</text>
            </g>
            <g
              v-else class="card-rel__row" :data-row="row.id" :data-sub="row.sub || undefined" :data-tone="row.tone" :data-selected="pill === row.id || undefined" tabindex="0" role="button"
              :aria-pressed="pill === row.id" :aria-label="`${row.label}, ${row.n}`" data-test="relations-pill" @click="askPill(row.id)" @keydown="onPillKey($event, row.id)"
            >
              <path v-if="row.sub" class="card-rel__tree" :d="`M${row.x - 14} ${row.y}H${row.x}`" />
              <rect class="card-rel__pill" :x="row.x" :y="row.y - (row.sub ? 11 : 14)" :width="row.w" :height="row.sub ? 22 : 28" :rx="row.sub ? 11 : 14" />
              <rect v-if="row.frac" class="card-rel__fill" :x="row.x" :y="row.y - (row.sub ? 11 : 14)" :width="Math.max(row.sub ? 22 : 28, row.w * row.frac)" :height="row.sub ? 22 : 28" :rx="row.sub ? 11 : 14" />
              <path v-if="row.icon" class="card-rel__rowicon" :d="ICON[row.icon]" :transform="`translate(${row.x + 9} ${row.y - 7}) scale(${14 / 24})`" />
              <text :x="row.x + (row.icon ? 33 : 11)" :y="row.y">{{ row.label }}</text>
              <g class="card-rel__cnt"><rect :x="row.x + row.w - String(row.n).length * 7 - 20" :y="row.y - (row.sub ? 8 : 11)" :width="String(row.n).length * 7 + 16" :height="row.sub ? 16 : 22" rx="9" /><text :x="row.x + row.w - 4 - (String(row.n).length * 7 + 16) / 2" :y="row.y">{{ row.n }}</text></g>
            </g>
          </template>
        </template>
        <g
          v-for="b in bubbles" :key="b.key" class="card-rel__node" :data-key="b.key" :data-slot="b.slot" :data-hue="b.hue" :data-state="b.state"
          :data-center="b.slot === 'centre' || undefined" :data-dim="b.dim || undefined" :data-joined="b.key === joined || undefined" tabindex="0" role="button" :aria-label="b.aria"
          :transform="`translate(${b.x.toFixed(1)} ${b.y.toFixed(1)})`" data-test="relations-node" @mousedown="onMouseDown" @click="onClick($event, b.key)" @dblclick="!$event.shiftKey && recentre(b.key)" @keydown="onKey($event, b.key)"
        >
          <title>{{ b.tip }}</title>
          <circle v-if="b.slot === 'centre'" class="card-rel__halo" :r="b.r + 7" />
          <circle v-for="k in b.ghosts" :key="`g${k}`" class="card-rel__ghost" :cx="-5 * (b.ghosts - k + 1)" :cy="5 * (b.ghosts - k + 1)" :r="b.r" />
          <circle v-if="b.state === 'running'" class="card-rel__breath" :r="b.r + 5" data-test="relations-breath" />
          <clipPath :id="`card-rel-clip-${b.i}`"><circle :r="Math.max(0.1, b.r - 1.5)" /></clipPath>
          <circle class="card-rel__disc" :r="b.r" />
          <g :clip-path="`url(#card-rel-clip-${b.i})`">
            <image v-if="b.face && !failed.has(b.face)" :href="b.face" @error="failed.add(b.face)" :x="-b.r" :y="-b.r" :width="2 * b.r" :height="2 * b.r" preserveAspectRatio="xMidYMid slice" />
            <g v-else class="card-rel__glyph" :transform="`scale(${b.r / 20})`" data-test="relations-glyph"><circle cx="0" cy="-6" r="6" /><path d="M-11 12a11 9 0 0 1 22 0z" /></g>
          </g>
          <circle class="card-rel__rim" :r="b.r" />
          <g v-if="b.state === 'done'" class="card-rel__check" :transform="`translate(${b.d.toFixed(1)} ${b.d.toFixed(1)})`" data-test="relations-done"><circle r="8" /><path d="M-3.5 0l2.4 2.4 4.6-4.8" /></g>
          <g v-if="b.p.entered" class="card-rel__num" :transform="`translate(${b.d.toFixed(1)} ${(-b.d).toFixed(1)})`"><circle r="9" /><text data-test="relations-entered">{{ b.p.entered }}</text></g>
          <g v-if="b.slot === 'top' && b.key !== DIRECTOR" class="card-rel__up" :transform="`translate(${b.r + 44} 0)`" data-test="relations-up" @click.stop="emit('up')" @dblclick.stop><rect x="-38" y="-9" width="76" height="18" rx="9" /><text>{{ t("card.relations.up") }}</text></g>
          <g v-if="b.badge" class="card-rel__badge" :transform="`translate(${(-b.r * 0.5).toFixed(1)} ${(-b.r - 8).toFixed(1)})`"><rect :x="-(b.badge.length * 3 + 12)" y="-9" :width="b.badge.length * 6 + 24" height="18" rx="9" /><text data-test="relations-sessions">{{ b.badge }}</text></g>
          <template v-if="b.lines.length">
            <template v-if="b.label.side === 'inside' && b.label.place">
              <rect class="card-rel__lblbg" :x="(b.label.box.x - b.x - 4).toFixed(1)" :y="(b.label.box.y - b.y - 2).toFixed(1)" :width="b.label.box.w + 8" :height="b.label.box.h + 4" rx="4" data-test="relations-label-inside" />
              <text v-for="(line, k) in b.lines" :key="k" :class="`card-rel__l${k + 1}`" :text-anchor="b.label.place.anchor" :x="b.label.place.dx.toFixed(1)" :y="(b.label.place.dy + k * 14).toFixed(1)">{{ line }}<tspan v-if="!k && b.mark" dx="6" :class="b.state === 'running' ? 'card-rel__live' : 'card-rel__l3'">{{ b.mark }}</tspan></text>
            </template>
            <template v-else-if="b.label.side === 'right'">
              <text v-for="(line, k) in b.lines" :key="k" :class="`card-rel__l${k + 1}`" :x="b.r + 10" :y="((k - (b.lines.length - 1) / 2) * 14 + 4).toFixed(1)">{{ line }}<tspan v-if="!k && b.mark" dx="6" :class="b.state === 'running' ? 'card-rel__live' : 'card-rel__l3'">{{ b.mark }}</tspan></text>
            </template>
            <template v-else>
              <rect v-if="b.slot === 'centre'" class="card-rel__lblbg" x="-125" :y="b.r + 6" width="250" :height="b.lines.length * 15 + 6" rx="4" />
              <text v-for="(line, k) in b.lines" :key="k" :class="`card-rel__l${k + 1}`" text-anchor="middle" :y="y(b.label.side, b.r, k, b.state === 'running').toFixed(1)">{{ line }}<tspan v-if="!k && b.mark" dx="6" :class="b.state === 'running' ? 'card-rel__live' : 'card-rel__l3'">{{ b.mark }}</tspan></text>
            </template>
          </template>
        </g>
        <g class="card-rel__fx" aria-hidden="true">
          <circle v-for="m in marks" :key="m.id" :class="m.cls" :cx="m.x.toFixed(1)" :cy="m.y.toFixed(1)" :r="m.r.toFixed(1)" :style="m.o === undefined ? undefined : { opacity: m.o.toFixed(2) }" :data-hue="m.hue" :data-test="m.test" />
        </g>
      </svg>
      <p v-if="note" class="card-rel__note" data-test="relations-note">{{ note }}</p>
    </div>
    <slot name="frieze" />
    <div class="card-rel__legend" data-test="relations-legend">
      <template v-for="l in legend" :key="l.label">
        <span v-if="l.post" :data-hue="l.hue" data-test="relations-legend-post"><b class="card-rel__lg-post">{{ l.label }}</b></span>
        <span v-else :data-hue="l.hue" data-test="relations-legend-role"><i />{{ l.label }}</span>
      </template>
      <span>{{ t("card.relations.legendOrder") }}</span><span>{{ t("card.relations.legendArea") }}</span><span>{{ t("card.relations.legendLine") }}</span><span><i class="card-rel__lg-sq" />{{ t("card.relations.legendDeposit") }}</span><span>{{ t("card.relations.legendStacked") }}</span><span>{{ t("card.relations.legendRing") }}</span><span>{{ t("card.relations.legendDone") }}</span>
    </div>
  </div>
</template>
