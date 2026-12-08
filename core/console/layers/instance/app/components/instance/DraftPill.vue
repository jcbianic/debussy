<script setup lang="ts">
// The header's « Publier (N) », on every page: what waits in the instance's draft (the writes of a session or of the engine; the
// Director's own gestures are published at once), and how the last publication went. One state at a time (utils/draft.ts): to publish,
// asked, in progress, published (for a moment), conflict, failed, or merged and not aligned. Its popover lists the subjects, gives the
// one act (publish: asked of the engine, which takes it), the pull request, and what the alignment says (invalid files, a restart).
// Nothing is drawn when the instance keeps no draft or nothing is to be said.
import type { Change, Waiting } from "../../utils/instance";

const props = defineProps<{ draft: Waiting | null; state: DraftState | null; force: DraftForce | null; publishing: boolean; failure: string }>();
const open = defineModel<boolean>("open", { default: false });
const emit = defineEmits<{ publish: []; restart: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const state = computed(() => props.state);
const o = computed(() => props.draft?.outcome ?? null);
const n = computed(() => props.draft?.count ?? 0);
const pr = computed(() => o.value?.url.match(/\/pull\/(\d+)/)?.[1] ?? "");
// The four states that ask something of the Director carry a word; the others, the engine at work or a thing done, do not.
const word = computed(() => {
  switch (state.value) {
    case "pending": return t("instance.draft.pending");
    case "failed": return t("instance.draft.failedHead");
    case "conflict": return t("instance.draft.conflictHead");
    case "align_refused": return t("instance.draft.unaligned");
    default: return "";
  }
});
const label = computed(() => {
  const [count, at] = [n.value, pr.value];
  switch (state.value) {
    case "pending": return t("instance.draft.ariaPending", { n: count }, count);
    case "asked": return t("instance.draft.ariaAsked", { n: count });
    case "publishing": return t("instance.draft.ariaPublishing", { n: count });
    case "published": return alerts(o.value)
      ? t("instance.draft.ariaPublishedAlert", { pr: `#${at}`, invalid: o.value!.invalid.length, restart: o.value!.restart.length })
      : t("instance.draft.ariaPublished", { pr: `#${at}` });
    case "conflict": return t("instance.draft.ariaConflict", { n: count });
    case "failed": return t("instance.draft.ariaFailed", { n: count });
    case "align_refused": return t("instance.draft.ariaMerged", { pr: `#${at}`, n: o.value?.blockers.length ?? 0 });
    default: return "";
  }
});
const icon = computed(() => ({
  pending: "i-lucide-git-pull-request", asked: "i-lucide-hourglass", publishing: "i-lucide-loader", published: "i-lucide-check",
  conflict: "i-lucide-git-pull-request-closed", failed: "i-lucide-circle-x", align_refused: "i-lucide-git-merge",
})[state.value ?? "pending"]);
const changes = computed(() => (o.value?.restart ?? []).map((c: Change) => changeSaid(c, tongue.value)));
const publishWord = computed(() => (state.value === "conflict" ? t("instance.draft.republish") : state.value === "failed" ? t("instance.draft.retry") : t("instance.draft.publish")));
const head = computed(() => {
  switch (state.value) {
    case "pending": return t("instance.draft.head");
    case "asked": return t("instance.draft.askedHead");
    case "publishing": return t("instance.draft.publishing");
    case "published": return t("instance.draft.publishedHead");
    case "conflict": return t("instance.draft.conflictHead");
    case "failed": return t("instance.draft.failedHead");
    default: return t("instance.draft.mergedHead");
  }
});
const canPublish = computed(() => state.value === "pending" || state.value === "conflict" || state.value === "failed");
function publish() { open.value = false; emit("publish"); }
function restart() { open.value = false; emit("restart"); }
</script>

<template>
  <UPopover v-if="state" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="draft-pill" :data-state="state" :data-force="force" :aria-label="label" :title="label" data-test="draft-pill">
      <UIcon :name="icon" class="icon-s" />
      <span v-if="word" class="draft-pill__word">{{ word }}</span>
      <span v-if="state === 'published' && pr">#{{ pr }}</span>
      <span v-if="state === 'align_refused'" class="draft-pill__chip"><UIcon name="i-lucide-file-warning" class="icon-s" />{{ o?.blockers.length }}</span>
      <template v-else-if="state === 'published'">
        <span v-if="o?.invalid.length" class="draft-pill__chip" data-tone="warn"><UIcon name="i-lucide-file-warning" class="icon-s" />{{ o.invalid.length }}</span>
        <span v-if="changes.length" class="draft-pill__chip" data-tone="warn"><UIcon name="i-lucide-rotate-cw" class="icon-s" />{{ changes.length }}</span>
      </template>
      <span v-else-if="force === 'act' || state === 'conflict'" class="draft-pill__n num">{{ n }}</span>
    </button>
    <template #content>
      <div class="draft-pop" role="dialog" :aria-label="t('instance.draft.popLabel')" data-test="draft-pop">
        <p class="draft-pop__head" :data-tone="state === 'conflict' || state === 'failed' ? 'bad' : state === 'align_refused' ? 'warn' : undefined">
          <UIcon :name="icon" class="icon-s" />
          <b>{{ head }}</b>
          <BasePill v-if="state === 'pending'" tone="active" outline>{{ t("instance.draft.waiting", { n }) }}</BasePill>
          <BasePill v-else-if="state === 'asked' || state === 'publishing'" :tone="state === 'asked' ? 'neutral' : 'active'" outline>{{ n }}</BasePill>
          <BasePill v-else-if="state === 'published'" tone="ok" outline>{{ t("instance.draft.branch") }}</BasePill>
          <BasePill v-else-if="state === 'align_refused'" tone="warn" outline>{{ t("instance.draft.root") }}</BasePill>
          <BasePill v-else tone="bad" outline>{{ t("instance.draft.kept", { n }) }}</BasePill>
        </p>
        <div v-if="state === 'publishing'" class="draft-pop__bar" role="progressbar" :aria-label="t('instance.draft.ariaPublishing', { n })" />
        <a v-if="o?.url && (state === 'published' || state === 'align_refused')" class="draft-pop__pr" :href="o.url" target="_blank" rel="noopener" data-test="draft-pr">
          <UIcon name="i-lucide-git-merge" class="icon-s" /><span class="num">#{{ pr }}</span><span class="draft-pop__title">{{ o.title }}</span><UIcon name="i-lucide-external-link" class="icon-s" />
        </a>
        <BaseNotice v-if="o?.why && state !== 'published'" :tone="state === 'align_refused' ? 'warn' : 'bad'" :icon="state === 'align_refused' ? 'i-lucide-file-warning' : state === 'failed' ? 'i-lucide-circle-x' : 'i-lucide-git-pull-request-closed'" data-test="draft-why">{{ o.why }}</BaseNotice>
        <ul v-if="n && state !== 'align_refused' && state !== 'published'" class="draft-pop__list" :data-tone="state === 'conflict' ? 'bad' : undefined">
          <li v-for="s in draft?.subjects" :key="s" data-test="draft-subject"><UIcon name="i-lucide-pencil" class="icon-s" /><span :title="s">{{ s }}</span></li>
        </ul>
        <template v-if="state === 'align_refused'">
          <ul class="draft-pop__list draft-pop__list--wrap" data-tone="warn"><li v-for="b in o?.blockers" :key="b" data-test="draft-blocker"><UIcon name="i-lucide-file-warning" class="icon-s" /><span>{{ b }}</span></li></ul>
        </template>
        <template v-if="state === 'published'">
          <template v-if="o?.invalid.length">
            <p class="draft-pop__label" data-tone="warn"><UIcon name="i-lucide-file-warning" class="icon-s" />{{ t("instance.draft.invalid") }} <span class="num">{{ o.invalid.length }}</span></p>
            <ul class="draft-pop__list draft-pop__list--wrap" data-tone="warn"><li v-for="f in o.invalid" :key="f" data-test="draft-invalid"><UIcon name="i-lucide-file-warning" class="icon-s" /><span>{{ f }}</span></li></ul>
          </template>
          <template v-if="changes.length">
            <p class="draft-pop__label" data-tone="warn"><UIcon name="i-lucide-rotate-cw" class="icon-s" />{{ t("instance.draft.restart") }} <span class="num">{{ changes.length }}</span></p>
            <ul class="draft-pop__list draft-pop__list--wrap" data-tone="warn"><li v-for="c in changes" :key="c" data-test="draft-restart"><UIcon name="i-lucide-rotate-cw" class="icon-s" /><span>{{ c }}</span></li></ul>
            <div class="draft-pop__acts"><UButton size="sm" color="neutral" variant="outline" icon="i-lucide-rotate-cw" :label="t('instance.draft.restartAct')" data-test="draft-restart-act" @click="restart" /></div>
          </template>
        </template>
        <p v-if="state === 'pending'" class="draft-pop__hint"><UIcon name="i-lucide-bot" class="icon-s" />{{ t("instance.draft.writtenBy") }}</p>
        <p v-else-if="state === 'asked'" class="draft-pop__hint">{{ t("instance.draft.askedHint") }}</p>
        <p v-else-if="state === 'publishing'" class="draft-pop__hint">{{ t("instance.draft.publishingHint") }}</p>
        <p v-else-if="state === 'conflict'" class="draft-pop__hint">{{ t("instance.draft.conflictHint") }}</p>
        <p v-else-if="state === 'align_refused'" class="draft-pop__hint">{{ t("instance.draft.mergedHint") }}</p>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="draft-failure">{{ failure }}</BaseNotice>
        <div v-if="canPublish" class="draft-pop__acts">
          <UButton size="sm" :color="state === 'pending' ? 'primary' : 'neutral'" :variant="state === 'pending' ? 'solid' : 'outline'" icon="i-lucide-git-pull-request" :loading="publishing"
                   data-test="draft-publish" @click="publish">{{ publishWord }} <span class="num">({{ n }})</span></UButton>
        </div>
      </div>
    </template>
  </UPopover>
</template>
