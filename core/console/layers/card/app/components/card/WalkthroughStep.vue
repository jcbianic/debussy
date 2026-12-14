<script setup lang="ts">
// A step, in two columns (the story on the left, the diff on the right; the story above under the container's width): its rank, its title and, when an anchor moved, « périmée »;
// its why (markdown); its point of attention in a box of its own; one pill per anchor, a link to it with the lines it anchors; its « Valider l'étape » button (a button, not an input: a click on an input would take the keys `v`, ← and →), and « Valider et passer à la suivante » (`mark`, then `next`) while the step is open and not the last. On the right, the hunk of each anchor (`opened` lists the bands unfolded, `<step>:<anchor>:<band>`; `unfold` asks for one), then the contexts the step quotes, folded (`open` lists those
// unfolded, a click asks to turn one over: `toggle`, by its place). A step outdated keeps all of it but the rows of the anchors
// that moved, which are a notice. Presents only.
import type { CardWalkStep } from "../../utils/cardWalkthrough";

const { t } = useI18n();
const route = useRoute();
defineProps<{ step: CardWalkStep; at: number; of: number; open: readonly number[]; opened?: ReadonlySet<string>; commit?: string }>();
const emit = defineEmits<{ toggle: [context: number]; unfold: [anchor: number, band: number]; mark: [on: boolean]; next: [] }>();
const bands = (opened: ReadonlySet<string> | undefined, at: number, j: number) => [...(opened ?? [])].flatMap((k) => { const [s, a, b] = k.split(":").map(Number); return s === at && a === j ? [b!] : []; });
const pad = (n: number) => String(n).padStart(2, "0");
const lines = (c: { line: number; end: number }) => (c.end > c.line ? `${c.line}–${c.end}` : `${c.line}`);
const file = (path: string) => path.split("/").at(-1);
/** A context's lines as rows of the diff's own drawing (no side to number but the new one), so that the language colours them. */
const rowsOf = (c: CardWalkStep["contexts"][number]) => c.body.split("\n").map((text, i) => ({ kind: "ctx" as const, old: null, new: c.line + i, text }));
const tokens = (c: CardWalkStep["contexts"][number]) => cardDiffTokens(rowsOf(c), c.path);
</script>

<template>
  <article :id="cardWalkStepId(at)" class="card-walk__step" :data-outdated="step.outdated || undefined" data-test="walk-step">
    <div class="card-walk__story" data-test="walk-story">
      <header class="card-walk__head">
        <span class="num" data-test="walk-step-rank">{{ t("card.walkthrough.rank", { at: pad(at + 1), of: pad(of) }) }}</span>
        <h3 data-test="walk-step-title">{{ step.title }}</h3>
        <BasePill v-if="step.outdated" tone="warn" data-test="walk-outdated">{{ t("card.walkthrough.outdated") }}</BasePill>
        <BasePill v-if="step.validated" tone="ok" data-test="walk-validated">{{ t("card.walkthrough.validated") }}</BasePill>
      </header>
      <div class="card-walk__why" data-test="walk-why"><BaseMarkdown :text="step.why" /></div>
      <aside v-if="step.attention" class="card-walk__heed" data-test="walk-attention">
        <UIcon name="i-lucide-triangle-alert" aria-hidden="true" />
        <div><b>{{ t("card.walkthrough.attention") }}</b><BaseMarkdown :text="step.attention" /></div>
      </aside>
      <nav v-if="step.anchors.length" class="card-walk__pills" :aria-label="t('card.walkthrough.anchors')">
        <NuxtLink v-for="(a, j) in step.anchors" :key="j" :to="{ query: route.query, hash: '#' + cardWalkAnchorId(at, j) }" replace :data-state="a.state" data-test="walk-pill">
          <span class="mono">{{ file(a.path) }}:{{ lines(a) }}</span>
          <span v-if="a.state === 'rows'" class="num"><b class="card-walk__add">+{{ a.added }}</b> <b class="card-walk__del">−{{ a.removed }}</b></span>
        </NuxtLink>
      </nav>
      <div class="card-walk__actions" data-test="walk-actions">
        <button type="button" class="card-walk__seen" :aria-pressed="step.validated" data-test="walk-seen" @click="emit('mark', !step.validated)">
          <UIcon :name="step.validated ? 'i-lucide-circle-check' : 'i-lucide-circle'" aria-hidden="true" /> {{ step.validated ? t("card.walkthrough.validated") : t("card.walkthrough.validate") }}
        </button>
        <button v-if="!step.validated && at < of - 1" type="button" class="card-walk__seen" data-test="walk-seen-next" @click="emit('mark', true); emit('next')">{{ t("card.walkthrough.validateNext") }}</button>
      </div>
    </div>
    <div class="card-walk__diffs" data-test="walk-diffs">
      <CardWalkthroughAnchor v-for="(a, j) in step.anchors" :id="cardWalkAnchorId(at, j)" :key="j" :anchor="a" :commit="commit" :open="bands(opened, at, j)" @unfold="(b) => emit('unfold', j, b)" />
      <section v-if="step.contexts.length" class="card-walk__contexts" data-test="walk-contexts">
        <h4>{{ t("card.walkthrough.contexts", { n: step.contexts.length }) }}</h4>
        <div v-for="(c, i) in step.contexts" :key="i" class="card-walk__context" :data-open="open.includes(i) || undefined" data-test="walk-context">
          <button type="button" :aria-expanded="open.includes(i)" data-test="walk-context-head" @click="emit('toggle', i)">
            <UIcon :name="open.includes(i) ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" aria-hidden="true" />
            <b class="mono">{{ c.path }}</b><span class="num mono">:{{ lines(c) }}</span>
          </button>
          <div v-if="open.includes(i)" class="diff diff--rows mono" data-test="walk-context-body">
            <div v-for="(r, j) in rowsOf(c)" :key="j" data-kind="ctx">
              <span class="diff__gut" /><i class="diff__n" data-side="old" /><i class="diff__n" data-side="new">{{ r.new }}</i><code><BaseTokens v-if="r.text" :tokens="tokens(c)[j]!" /><template v-else>{{ " " }}</template></code>
            </div>
          </div>
        </div>
      </section>
    </div>
  </article>
</template>
