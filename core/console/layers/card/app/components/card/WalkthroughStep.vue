<script setup lang="ts">
// `reading` is the anchor read; the list names each anchor of a file that has several. The story is above the diff under the container's width; beside it, its why and its list scroll each in its zone (`trackCardWalkStory`). « Valider l'étape » is a button, not an input: a click on an input would take the keys `v`, ← and →. An outdated step keeps all of it but the rows of the anchors that moved, which are a notice. Presents only. `v-memo`: the slot forwarded to the anchors would otherwise draw them all again at each anchor read.
import type { CardWalkStep } from "../../utils/cardWalkthrough";
import type { CardReviewComment } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const route = useRoute();
const props = defineProps<{ step: CardWalkStep; at: number; of: number; open: readonly number[]; opened?: ReadonlySet<string>; commit?: string; reading?: number; flash?: number; marking?: boolean; queue?: readonly CardReviewComment[] }>();
const hover = ref<readonly number[]>([]);   // the anchors lit
const story = ref<HTMLElement>();
trackCardWalkStory(() => story.value, () => props.reading);
const rankOf = (j: number, step: CardWalkStep) => step.files.find((f) => f.anchors.includes(j))!.rank;
const emit = defineEmits<{ toggle: [context: number]; unfold: [anchor: number, band: number]; mark: [on: boolean]; next: []; go: [anchor: number]; list: [anchor: number]; comment: [c: CardReviewComment]; amend: [index: number, text: string, files: File[]]; discard: [index: number] }>();
// One array an anchor, kept while no band opens: a new one at each render would draw every anchor again at each anchor read.
const bands = computed(() => props.step.anchors.map((_, j) => [...(props.opened ?? [])].flatMap((k) => { const [s, a, b] = k.split(":").map(Number); return s === props.at && a === j ? [b!] : []; })));
const pad = (n: number) => String(n).padStart(2, "0");
const address = (at: number, j: number) => ({ query: route.query, hash: "#" + cardWalkAnchorId(at, j) });
const lines = (c: { line: number; end: number }) => (c.end > c.line ? `${c.line}–${c.end}` : `${c.line}`);
const rowsOf = (c: CardWalkStep["contexts"][number]) => c.body.split("\n").map((text, i) => ({ kind: "ctx" as const, old: null, new: c.line + i, text }));
const tokens = (c: CardWalkStep["contexts"][number]) => cardDiffTokens(rowsOf(c), c.path);
</script>

<template>
  <article :id="cardWalkStepId(at)" class="card-walk__step" :data-outdated="step.outdated || undefined" data-test="walk-step">
    <div ref="story" class="card-walk__story" data-test="walk-story">
      <header class="card-walk__head">
        <span class="num" data-test="walk-step-rank">{{ t("card.walkthrough.rank", { at: pad(at + 1), of: pad(of) }) }}</span>
        <h3 data-test="walk-step-title">{{ step.title }}</h3>
        <span v-if="step.files.length" class="card-walk__tally num" data-test="walk-step-figures">{{ t("card.walkthrough.files", { n: step.files.length }) }} · <b class="card-walk__add">+{{ step.added }}</b> <b class="card-walk__del">−{{ step.removed }}</b></span>
        <BasePill v-if="step.outdated" tone="warn" data-test="walk-outdated">{{ t("card.walkthrough.outdated") }}</BasePill>
        <BasePill v-if="step.validated" tone="ok" data-test="walk-validated">{{ t("card.walkthrough.validated") }}</BasePill>
      </header>
      <div class="card-walk__said" data-test="walk-said">
        <div class="card-walk__why" data-test="walk-why"><BaseMarkdown :text="step.why" /><slot name="ask" on="why" /></div>
        <aside v-if="step.attention" class="card-walk__heed" data-test="walk-attention">
          <UIcon name="i-lucide-triangle-alert" aria-hidden="true" />
          <div><b>{{ t("card.walkthrough.attention") }}</b><BaseMarkdown :text="step.attention" /></div>
        </aside>
      </div>
      <ol v-if="step.files.length" class="card-walk__files" :aria-label="t('card.walkthrough.anchors')">
        <li v-for="f in step.files" :key="f.path" :data-reading="f.anchors.includes(reading!) || undefined" :data-linked="f.anchors.some((j) => hover.includes(j)) || undefined" data-test="walk-file" @mouseenter="hover = f.anchors" @mouseleave="hover = []">
          <NuxtLink :id="f.anchors.length === 1 ? cardWalkLinkId(at, f.anchors[0]!) : undefined" :to="address(at, f.anchors[0]!)" :aria-current="f.anchors.length === 1 && reading === f.anchors[0] ? 'location' : undefined" replace @click.prevent="emit('go', f.anchors[0]!)">
            <span class="num">{{ f.rank }}</span><span class="mono">{{ f.path }}</span>
            <span v-if="f.anchors.some((j) => step.anchors[j]!.state === 'rows')" class="num"><b class="card-walk__add">+{{ f.added }}</b> <b class="card-walk__del">−{{ f.removed }}</b></span>
          </NuxtLink>
          <ul v-if="f.anchors.length > 1" class="card-walk__chunks">
            <li v-for="j in f.anchors" :key="j" :data-legend="step.anchors[j]!.legend ? '' : undefined" @mouseenter="hover = [j]" @mouseleave="hover = f.anchors">
              <NuxtLink :id="cardWalkLinkId(at, j)" class="card-walk__chunk" :to="address(at, j)" :aria-current="reading === j ? 'location' : undefined" :data-state="step.anchors[j]!.state === 'outdated' ? 'outdated' : undefined" :title="step.anchors[j]!.state === 'outdated' ? t('card.walkthrough.chunkOutdated') : undefined" replace data-test="walk-chunk" @click.prevent="emit('go', j)">
                <span class="card-walk__span"><UIcon v-if="step.anchors[j]!.state === 'outdated'" name="i-lucide-history" aria-hidden="true" />{{ cardWalkLines(step.anchors[j]!, tongue) }}</span>
                <span v-if="step.anchors[j]!.legend">{{ step.anchors[j]!.legend }}</span>
              </NuxtLink>
            </li>
          </ul>
          <p v-else-if="step.anchors[f.anchors[0]!]!.legend" class="card-walk__legend" data-test="walk-legend">{{ step.anchors[f.anchors[0]!]!.legend }}</p>
        </li>
      </ol>
      <div class="card-walk__actions" data-test="walk-actions">
        <button type="button" class="card-walk__seen" :disabled="marking" :aria-pressed="step.validated" data-test="walk-seen" @click="emit('mark', !step.validated)">
          <UIcon :name="step.validated ? 'i-lucide-circle-check' : 'i-lucide-circle'" aria-hidden="true" /> {{ step.validated ? t("card.walkthrough.validated") : t("card.walkthrough.validate") }}
        </button>
        <button v-if="!step.validated && at < of - 1" type="button" class="card-walk__seen" :disabled="marking" data-test="walk-seen-next" @click="emit('mark', true); emit('next')">{{ t("card.walkthrough.validateNext") }}</button>
        <slot name="ask" on="step" />
      </div>
    </div>
    <div class="card-walk__diffs" data-test="walk-diffs">
      <CardWalkthroughAnchor v-for="(a, j) in step.anchors" :id="cardWalkAnchorId(at, j)" :key="j" v-memo="[a, commit, bands[j], queue, flash === j, hover.includes(j)]" :anchor="a" :commit="commit" :rank="rankOf(j, step)" :place="step.anchors.length > 1 ? { at: j + 1, of: step.anchors.length } : undefined" :linked="hover.includes(j)" :flash="flash === j" :open="bands[j]" :queue="queue" @comment="(c) => emit('comment', c)" @amend="(i, text, files) => emit('amend', i, text, files)" @discard="(i) => emit('discard', i)" @hover="(on) => hover = on ? step.files[rankOf(j, step) - 1]!.anchors : []" @unfold="(b) => emit('unfold', j, b)" @list="emit('list', j)"><template #ask="line"><slot name="ask" on="lines" v-bind="line" /></template></CardWalkthroughAnchor>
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
