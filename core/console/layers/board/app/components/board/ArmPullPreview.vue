<script setup lang="ts">
// The right of the « Depuis une PR » tab (card 442): the pull request read, seen before it is armed: what it says, its branches, its text, then
// either the refusal arming it would meet (and no button), or the card type (each says the state its card is born in), the text added to
// the brief, what will happen, and the button that arms it. Presenter: the region reads and arms.
import { boardPullBirth, boardPullOwedText, boardPullStateOf, boardPullStateText, type BoardPull, type BoardPullEntry } from "../../utils/boardArmPull.ts";

const props = defineProps<{ pull: BoardPull | null; previewing: boolean; types: { id: string; label: string; birth: string }[]; entries: readonly BoardPullEntry[]; states: { id: string; label: string }[]; busy: boolean; error: string }>();
const type = defineModel<string>("type", { required: true });
const state = defineModel<string>("state", { required: true });
const brief = defineModel<string>("brief", { required: true });
const { t } = useI18n();
const tongue = useTongue();
/** What a card born at the state chosen still owes, as the core says it. */
const owed = computed(() => { const e = props.entries.find((x) => x.state === state.value); return e ? boardPullOwedText(e, tongue.value) : ""; });
/** The state it will be born at: the one chosen, else its type's birth. */
const entered = computed(() => props.entries.find((x) => x.state === state.value)?.label ?? boardPullBirth(props.states, props.types.find((x) => x.id === type.value) ?? { birth: "" }));
</script>

<template>
  <aside class="board-arm__preview" data-test="board-pull-preview" aria-live="polite">
    <p v-if="previewing" class="board-arm__empty board-arm__hint">{{ t("board.arm.pull.previewing") }}</p>
    <template v-else-if="pull">
      <h3><span class="num">#{{ pull.number }}</span> {{ pull.title }}</h3>
      <p class="pull-state">
        <span class="pill" :data-state="boardPullStateOf(pull)">{{ boardPullStateText(pull, tongue) }}</span>
        <span class="board-arm__facts">{{ pull.ref.split("#")[0] }} · {{ t("board.arm.pull.by", { author: pull.author }) }}</span>
      </p>
      <dl class="pull-branches"><dt>{{ t("board.arm.pull.head") }}</dt><dd>{{ pull.head }}</dd><dt>{{ t("board.arm.pull.base") }}</dt><dd>{{ pull.base }}</dd></dl>
      <div class="board-arm__body" data-test="board-pull-body">{{ pull.body || t("board.arm.noText") }}</div>
      <a v-if="pull.url" :href="pull.url" target="_blank" rel="noopener" class="board-arm__link">{{ t("board.arm.seeOnGithub") }}</a>
      <UAlert v-if="pull.refusal" color="error" variant="subtle" :title="pull.why" :description="pull.refusal" data-test="board-pull-refusal" />
      <template v-else>
        <fieldset class="types" data-test="board-pull-types">
          <legend>{{ t("board.arm.pull.type") }}</legend>
          <div class="types__opts">
            <label v-for="x in types" :key="x.id">
              <input v-model="type" type="radio" name="board-pull-type" :value="x.id" data-test="board-pull-type">{{ x.label }}<span>{{ t("board.arm.pull.birth", { state: boardPullBirth(states, x) }) }}</span>
            </label>
          </div>
        </fieldset>
        <fieldset v-if="entries.length" class="types" data-test="board-pull-states">
          <legend>{{ t("board.arm.pull.entry") }}</legend>
          <div class="types__opts">
            <label v-for="e in entries" :key="e.state"><input v-model="state" type="radio" name="board-pull-state" :value="e.state" data-test="board-pull-state">{{ e.label }}</label>
          </div>
          <small v-if="owed" data-test="board-pull-owed">{{ owed }}</small>
        </fieldset>
        <details class="more">
          <summary>{{ t("board.arm.pull.briefMore") }}</summary>
          <BaseComposer v-model="brief" surface="card-brief" mode="form" optional :placeholder="t('board.arm.pull.briefPlaceholder')" :aria-label="t('board.arm.pull.briefMore')" data-test="board-pull-brief" />
          <small>{{ t("board.arm.pull.briefHelp") }}</small>
        </details>
        <p class="pull-consequence" data-test="board-pull-consequence">{{ t("board.arm.pull.consequence", { state: entered, head: pull.head }) }}<span v-if="pull.draft"> {{ t("board.arm.pull.draftStays") }}</span></p>
        <UAlert v-if="error" color="error" variant="subtle" :title="error" data-test="board-pull-error" />
        <UButton type="submit" icon="i-lucide-git-pull-request-arrow" :label="t('board.arm.pull.submit', { n: pull.number })" :loading="busy" :disabled="!type" block data-test="board-pull-submit" />
      </template>
    </template>
    <p v-else class="board-arm__empty board-arm__hint">{{ t("board.arm.pull.hint") }}</p>
  </aside>
</template>
