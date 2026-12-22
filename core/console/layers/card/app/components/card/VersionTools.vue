<script setup lang="ts">
// What a version's row says and offers, the same in the card's tab and on the artifact's page: « ancienne », the verdict, the views, the details (ⓘ).
import type { CardArtifact, CardRevision, CardShelf, CardVersion } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";

const { t } = useI18n();
const { shortTime } = useFormat();
const props = defineProps<{ shelf: CardShelf; version: CardVersion; card: number; deposit?: CardArtifact; views: readonly CardTextView[]; revision?: CardRevision | null }>();
const emit = defineEmits<{ latest: [] }>();
const view = defineModel<CardTextView>({ default: "formatted" });
const older = computed(() => props.version.n !== props.shelf.versions.at(-1)?.n);
const awaited = computed(() => !props.version.decision && cardVersionState(props.shelf, props.version) === "awaited");
const shown = computed(() => cardViewShown(view.value, props.views));
const LABELS = computed(() => ({ formatted: t("card.artifactPage.formatted"), source: t("card.artifactPage.source"), changes: t("card.artifactPage.changes") }));
const ICONS = { formatted: "i-lucide-book-open", source: "i-lucide-code", changes: "i-lucide-file-diff" };
// In a narrow row Changements is its icon alone: its counts stay in its hint.
const counts = (r: CardRevision) => (r.added + r.removed ? `+${r.added} −${r.removed}` : `· ${t("card.artifactPage.changesNone")}`);
const hint = (id: CardTextView) => (id === "changes" && props.revision ? `${LABELS.value[id]} ${counts(props.revision)}` : LABELS.value[id]);
const options = computed(() => props.views.map((id) => ({ id, label: LABELS.value[id], hint: hint(id), icon: ICONS[id] })));
const made = computed(() => props.deposit ?? props.version.deposits[0]);
// A server is deposited with no file (the route answers not found), and a prototype is opened by its own frame.
const NO_RAW_FILE = ["server", "prototype", "link"];
// Of several files, only the one the page's selector names is sure to be the one shown: a whole form draws them all, or its last, and the images have their own steps.
const file = computed(() => {
  const only = props.version.deposits.length === 1;
  const picked = !!props.deposit && !CARD_WHOLE_FORMS.includes(props.shelf.form) && !cardArtifactIsImage(props.deposit);
  const d = only ? props.version.deposits[0] : picked ? props.deposit : undefined;
  return d && !d.pruned && !NO_RAW_FILE.includes(props.shelf.form) ? d : undefined;
});
const commit = computed(() => (props.version.commit || made.value?.commit || "").slice(0, 7));
const gestures = computed(() => shown.value === "formatted" && cardLineCommentable(props.shelf.form) && (props.deposit ? [props.deposit] : props.version.deposits).some((d) => !d.pruned && cardArtifactIsMarkdown(d)));
</script>

<template>
  <span v-if="older" class="card-version-old" data-test="artifact-older">
    <span class="old-txt">{{ t("card.versions.olderShort") }} · </span><button type="button" class="card-version-old__latest" :title="t('card.versions.olderHint')" data-test="artifact-latest" @click="emit('latest')"><UIcon name="i-lucide-history" class="old-ico" aria-hidden="true" /><span class="old-txt">{{ t("card.versions.latest") }}</span></button>
  </span>
  <BasePill v-if="version.decision" :tone="version.decision.green ? 'ok' : 'bad'" outline :title="version.decision.text" data-test="artifact-decision"><UIcon :name="version.decision.green ? 'i-lucide-check' : 'i-lucide-x'" class="verdict-ico" aria-hidden="true" /><span class="verdict-txt">{{ version.decision.text }}</span></BasePill>
  <BasePill v-else-if="awaited" tone="warn" outline :title="t('card.versions.awaited')" data-test="artifact-decision"><UIcon name="i-lucide-clock" class="verdict-ico" aria-hidden="true" /><span class="verdict-txt">{{ t("card.versions.awaited") }}</span></BasePill>
  <BaseSegmented v-if="views.length > 1" :model-value="shown" :options="options" :label="t('card.artifactPage.view')" data-test="artifact-views" @update:model-value="view = $event">
    <template #option="o">
      <span class="seg-txt">{{ o.label }}<template v-if="o.id === 'changes' && revision">{{ " " }}<template v-if="revision.added + revision.removed"><span class="seg-add">+{{ revision.added }}</span> <span class="seg-del">−{{ revision.removed }}</span></template><template v-else>· {{ t("card.artifactPage.changesNone") }}</template></template></span>
    </template>
  </BaseSegmented>
  <UPopover :content="{ side: 'bottom', align: 'end' }">
    <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-info" class="card-ico-btn" :aria-label="t('card.versions.info')" :title="t('card.versions.info')" data-test="artifact-info" />
    <template #content>
      <dl class="card-info" data-test="artifact-info-panel">
        <template v-if="made">
          <dt><BasePersonaFace :voice="{ name: made.actor_name, face: null }" size="s" /></dt>
          <dd><b>{{ made.actor_name }}</b><span class="num">{{ shortTime(made.at) }}<template v-if="commit"> · <span data-test="artifact-commit">{{ commit }}</span></template></span></dd>
        </template>
        <template v-if="file">
          <dt><UIcon name="i-lucide-file-text" class="icon-m" /></dt>
          <dd><a :href="cardArtifactUrl(card, file.id)" target="_blank" rel="noopener">{{ file.name }}<UIcon name="i-lucide-external-link" class="icon-s" /></a></dd>
        </template>
        <template v-if="gestures">
          <dt><UIcon name="i-lucide-message-square-text" class="icon-m" /></dt>
          <dd data-test="artifact-gestures"><span class="card-info__gestures" aria-hidden="true"><UIcon name="i-lucide-thumbs-up" class="icon-s" /><UIcon name="i-lucide-thumbs-down" class="icon-s" /><UIcon name="i-lucide-strikethrough" class="icon-s" /><UIcon name="i-lucide-message-square" class="icon-s" /></span>{{ t("card.versions.gestures") }}</dd>
        </template>
      </dl>
    </template>
  </UPopover>
</template>
