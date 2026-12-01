<script setup lang="ts">
// The wood of a clone: a vertical tree, the newest at the top, the trunk in the middle, the branches at work on its left and those at rest on its
// right, under two headers that count every branch of their side. The wood is SVG (strokes are CSS classes, never an attribute), the leaves are
// HTML placed by the same coordinates (utils/cardCloneLayout.ts). Presenter: the side, the order and the choice are the brick's, it only draws.
import { cloneWorktree, type CloneBranch, type CloneTree } from "../../utils/cardClone.ts";
import { cloneLayout, lanePath } from "../../utils/cardCloneLayout.ts";
import { shortPath } from "../../../../../app/utils/format.ts";

const props = defineProps<{ tree: CloneTree; narrow: boolean; width: number; selected?: string; dim?: readonly string[]; othersShown?: boolean }>();
const emit = defineEmits<{ select: [name: string]; open: [name: string]; others: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const layout = computed(() => cloneLayout(props.tree, props.narrow, props.width));
const lead = (side: "work" | "rest", x: number, y: number) => (side === "work" ? `M${x - 8} ${y} H${layout.value.lRight + 4}` : `M${x + 8} ${y} H${layout.value.rLeft - 4}`);
const worktree = (b: CloneBranch) => (b.state ? cloneWorktree(b.state, tongue.value) : null);
/** The colour of a lane: lost when its worktree is gone, bright when a session runs on it, amber when they are all held, else its side's. */
const laneKind = (b: CloneBranch) =>
  b.state?.missing ? "lost" : b.sessions.some((s) => s.status !== "held") ? "live" : b.sessions.length ? "held" : b.side;
/** A solid stroke is normalised to one unit so that it can grow (CSS draws it from 0 to 1); a dashed one keeps its pixels. */
const grows = (b: CloneBranch) => !["rest", "lost"].includes(laneKind(b));
const chosen = computed(() => layout.value.lanes.find((l) => l.branch.name === props.selected));
const itemId = (i: number) => `clone-item-${i}`;
const active = computed(() => { const i = layout.value.lanes.findIndex((l) => l.branch.name === props.selected); return i < 0 ? undefined : itemId(i); });
const othersTitle = computed(() => (props.othersShown ? t("card.clone.tree.othersHide") : t("card.clone.tree.othersShow")));
const dimmed = (name: string) => props.dim?.includes(name) || undefined;
const pick = (name: string) => { emit("select", name); emit("open", name); };
/** Enter, on the tree, opens the selected branch's panel: the tree's own key (a shortcut would also fire on a link the focus is on). */
const enter = () => { if (props.selected && chosen.value) emit("open", props.selected); };
const rootState = computed(() => (props.tree.root ? cloneWorktree(props.tree.root, tongue.value) : null));
/** The distances and the upstream of a branch, as the leaf says them: ↑ ahead, ↓ behind, then ⊘ deleted, ◌ none or ⇡ not pushed. */
const inds = (b: CloneBranch) => {
  const o = [
    { test: "clone-ahead", text: `↑${num(b.ahead)}`, tone: "info", title: t("card.clone.ahead", { n: b.ahead }) },
    { test: "clone-behind", text: `↓${num(b.behind)}`, tone: "warn", title: t("card.clone.behind", { n: b.behind }) },
  ];
  if (b.gone) o.push({ test: "clone-gone", text: "⊘", tone: "bad", title: t("card.clone.gone") });
  else if (!b.upstream) o.push({ test: "clone-noupstream", text: "◌", tone: "", title: t("card.clone.noUpstream") });
  else if (b.unpushed) o.push({ test: "clone-unpushed", text: `⇡${b.unpushed}`, tone: "info", title: t("card.clone.unpushed", { n: b.unpushed }) });
  return o;
};
const num = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(1).replace(".", ",").replace(",0", "")} k` : String(n));
</script>

<template>
  <div class="clone-tree" role="tree" tabindex="0" :aria-label="t('card.clone.tree.label')" :aria-activedescendant="active" :data-narrow="narrow || undefined" :style="{ width: `${layout.width}px`, height: `${layout.height}px`, '--sk-clone-tx': `${layout.tx}px` }" data-test="clone-graph" @keydown.enter.self.prevent="enter">
    <svg class="clone-wood" :width="layout.width" :height="layout.height" aria-hidden="true">
      <rect class="clone-band clone-band--work" x="0" y="0" :width="layout.tx" :height="layout.height" />
      <rect class="clone-band clone-band--rest" :x="layout.tx" y="0" :width="layout.width - layout.tx" :height="layout.height" />
      <path class="clone-trunk" :d="`M${layout.tx} ${layout.headY} V${layout.tailY}`" />
      <path class="clone-trunk clone-trunk--fade" :d="`M${layout.tx} ${layout.tailY - 1} V${layout.tailY + 34}`" />
      <path v-if="layout.foot.work || layout.foot.rest" class="clone-trunk clone-trunk--far" :d="`M${layout.tx} ${layout.tailY + 30} V${layout.bottom}`" />
      <path v-if="chosen && chosen.fy > layout.headY" class="clone-delay" :d="`M${layout.tx} ${layout.headY} V${chosen.fy}`" data-test="clone-delay" />
      <g v-for="s in layout.stops" :key="`${s.behind}-${s.fork}`">
        <circle class="clone-stop" :cx="layout.tx" :cy="s.y" :r="s.fork ? 3.4 : 2.5" />
        <text v-if="s.fork && s.behind" class="clone-tick" :data-side="s.tickSide < 0 ? 'work' : 'rest'" :x="layout.tx + s.tickSide * 11" :y="s.y + 3.5">−{{ num(s.behind) }}</text>
      </g>
      <g v-for="e in layout.elisions" :key="e.y">
        <rect class="clone-cut" :x="layout.tx - 5" :y="e.y - 9" width="10" height="18" />
        <path class="clone-trunk clone-trunk--far" :d="`M${layout.tx} ${e.y - 9} V${e.y + 9}`" />
        <text class="clone-elision" :x="layout.tx + 10" :y="e.y + 3.5" data-test="clone-elision">… {{ num(e.n) }} …</text>
      </g>
      <template v-for="f in [layout.foot.work, layout.foot.rest]" :key="f?.side">
        <g v-if="f" class="clone-lane clone-lane--rest clone-lane--foot">
          <path class="clone-lead" :d="lead(f.side, f.x, f.y)" />
          <path class="clone-stroke" :d="lanePath(f.x, f.y, f.y, f.fy, layout.tx)" />
        </g>
      </template>
      <g v-for="l in [...layout.lanes].reverse()" :key="l.branch.name" class="clone-lane" :class="`clone-lane--${laneKind(l.branch)}`" :data-selected="selected === l.branch.name || undefined" :data-dim="dimmed(l.branch.name)" data-test="clone-lane">
        <path class="clone-lead" :d="lead(l.side, l.x, l.y)" />
        <path class="clone-stroke" :d="lanePath(l.x, l.y, l.last, l.fy, layout.tx)" :pathLength="grows(l.branch) ? 1 : undefined" />
        <circle v-for="(d, i) in l.dots" :key="i" class="clone-dot" :class="{ 'clone-dot--open': d.open }" :cx="l.x" :cy="d.y" :r="l.side === 'rest' ? 3.4 : 4.4" data-test="clone-dot" />
        <path v-if="!l.dots.length" class="clone-ref" :d="`M${l.x - 5} ${l.y} H${l.x + 5}`" />
        <text v-if="l.more" class="clone-more" :x="l.x + (l.side === 'work' ? -8 : 8)" :y="l.moreY + 4" :data-side="l.side" data-test="clone-more">+{{ num(l.more) }}</text>
      </g>
      <circle class="clone-head" :cx="layout.tx" :cy="layout.headY" r="8.5" />
      <circle class="clone-headcore" :cx="layout.tx" :cy="layout.headY" r="3.6" />
    </svg>

    <div class="clone-sides" :style="{ height: `${layout.header}px` }" role="presentation">
      <div class="clone-side clone-side--work" :style="{ right: `${layout.width - Math.min(layout.lRight, layout.tx - (narrow ? 34 : 96))}px` }" data-test="clone-side-work">
        <UIcon name="i-lucide-folder-open" class="icon-s" />
        <span class="clone-side__label"><b>{{ t("card.clone.tree.work") }}</b><small v-if="!narrow">{{ t("card.clone.tree.workHint") }}</small></span>
        <span class="clone-side__count" data-test="clone-count-work">{{ tree.at_work }}</span>
      </div>
      <div class="clone-side clone-side--trunk" :style="{ left: `${layout.tx}px` }">
        <b><UIcon name="i-lucide-star" class="icon-s" /> {{ tree.trunk }}</b><small v-if="!narrow">{{ t("card.clone.tree.trunkHint") }}</small>
      </div>
      <div class="clone-side clone-side--rest" :style="{ left: `${Math.max(layout.rLeft, layout.tx + (narrow ? 34 : 96))}px` }" data-test="clone-side-rest">
        <UIcon name="i-lucide-moon" class="icon-s" />
        <span class="clone-side__label"><b>{{ t("card.clone.tree.rest") }}</b><small v-if="!narrow">{{ t("card.clone.tree.restHint") }}</small></span>
        <span class="clone-side__count" data-test="clone-count-rest">{{ tree.at_rest }}</span>
      </div>
    </div>

    <div class="clone-leaf clone-leaf--work clone-leaf--trunk" :style="{ top: `${layout.trunk.leafTop}px`, left: `${layout.lRight - layout.leafWidth.work}px`, width: `${layout.leafWidth.work}px` }" data-test="clone-trunk-leaf">
      <span class="clone-leaf__line"><code class="clone-leaf__name">{{ tree.trunk }}</code><span v-if="tree.head" class="clone-leaf__ind">{{ tree.head }}</span></span>
      <span class="clone-leaf__line">
        <span class="clone-tag"><UIcon name="i-lucide-folder" class="icon-s" />{{ t("card.clone.tree.root") }}<template v-if="rootState"> <span :data-tone="rootState.tone" :title="rootState.text">{{ rootState.glyph }}</span></template></span>
      </span>
    </div>
    <div v-for="(l, n) in layout.lanes" :id="itemId(n)" :key="l.branch.name" role="treeitem" class="clone-leaf" :class="`clone-leaf--${l.side}`" :aria-label="l.branch.name" :aria-selected="selected === l.branch.name" :data-selected="selected === l.branch.name || undefined" :data-dim="dimmed(l.branch.name)"
      :style="{ top: `${l.leafTop}px`, width: `${layout.leafWidth[l.side]}px`, ...(l.side === 'work' ? { left: `${layout.lRight - layout.leafWidth.work}px` } : { left: `${layout.rLeft}px` }) }"
      data-test="clone-leaf" @click="pick(l.branch.name)">
      <span class="clone-leaf__line">
        <UIcon v-if="l.branch.current" name="i-lucide-house" class="icon-s" :title="t('card.clone.current')" />
        <code class="clone-leaf__name" :title="l.branch.name">{{ l.branch.name }}</code>
        <template v-if="!narrow"><span v-for="i in inds(l.branch)" :key="i.test" class="clone-leaf__ind" :data-tone="i.tone" :title="i.title" :data-test="i.test">{{ i.text }}</span></template>
      </span>
      <span v-if="narrow" class="clone-leaf__line">
        <span v-for="i in inds(l.branch)" :key="i.test" class="clone-leaf__ind" :data-tone="i.tone" :title="i.title" :data-test="i.test">{{ i.text }}</span>
      </span>
      <span v-if="l.branch.worktree" class="clone-leaf__line">
        <span class="clone-tag" :data-tone="worktree(l.branch)?.tone" data-test="clone-leaf-worktree">
          <span :title="worktree(l.branch)?.text">{{ worktree(l.branch)?.glyph }}</span><code :title="l.branch.worktree">{{ shortPath(l.branch.worktree) }}</code>
        </span>
      </span>
      <span v-if="l.branch.card" class="clone-leaf__line clone-leaf__line--work" data-test="clone-leaf-card">
        <NuxtLink :to="cardPath({ id: l.branch.card })" class="clone-pill" :title="t('card.clone.card', { n: l.branch.card, title: l.branch.card_title })" data-test="clone-card" @click.stop>#{{ l.branch.card }}</NuxtLink>
        <SessionLink v-for="s in l.branch.sessions" :key="s.id" :session="s" class="clone-pill clone-pill--session" :data-held="s.status === 'held' || undefined" data-test="clone-session" @click.stop />
      </span>
    </div>
    <template v-for="f in [layout.foot.work, layout.foot.rest]" :key="f?.side">
      <div v-if="f" class="clone-leaf clone-leaf--foot" :class="`clone-leaf--${f.side}`"
        :style="{ top: `${f.leafTop}px`, width: `${layout.leafWidth[f.side]}px`, left: `${f.side === 'work' ? layout.lRight - layout.leafWidth.work : layout.rLeft}px` }" :data-test="`clone-foot-${f.side}`">
        <span class="clone-leaf__line">
          <button type="button" class="clone-others" :aria-expanded="!!othersShown" :title="othersTitle" @click="emit('others')">{{ t("card.clone.tree.others", { n: f.n }) }}</button>
        </span>
      </div>
    </template>
  </div>
</template>
