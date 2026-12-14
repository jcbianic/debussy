<script setup lang="ts">
// The head of one repository's diff: where it was read from (the source's icon), `base ← head` as compared, and its counts. What stops the diff
// is said under it: a missing base or clone as a warning, a missing head (a card with no branch yet) as a plain notice, each with where it was
// looked for and what to fix; and « Relire », which only asks the page to read the diff again. Nothing is deduced here: the brick says it all.
import { cardPullWord, type CardDiffSource } from "../../utils/cards.ts";

const { t } = useI18n();
const { ago } = useFormat();
const MENU_FROM = 4;
const props = defineProps<{ source: CardDiffSource; now: number; busy?: boolean; merging?: boolean }>();
const route = useRoute();
const stateWord = (state: string) => cardPullWord(state, t);
/** An option's tooltip: its number, its title and its state in words. */
const tip = (p: CardDiffSource["pulls"][number]) => [`#${p.number}`, p.title, stateWord(p.state)].filter(Boolean).join(" · ");
const read = computed(() => props.source.pulls.find((p) => p.read));
const name = computed(() => props.source.repository_name || t("card.changes.instance"));
/** Beyond four options a row of links no longer fits: the selector is a menu, with the same links. */
const menu = computed(() => props.source.pulls.length > MENU_FROM);
const items = computed(() => props.source.pulls.map((p) => ({ label: tip(p), to: { query: { ...route.query, pull: p.artifact } }, pull: p, onSelect: () => { chose.value = true; } })));
// Choosing in the menu closes it and navigates; the diff is read next, the button staying in place (aria-disabled, never disabled: a disabled button drops the focus).
// Once that read ends the focus is put back on the button, where the keyboard left it.
const trigger = ref<HTMLButtonElement | null>(null);
const chose = ref(false);
watch(() => props.busy, (now) => { if (!now && chose.value) { chose.value = false; nextTick(() => trigger.value?.focus()); } });
const emit = defineEmits<{ reread: []; merge: [artifact: number] }>();
// « Réessayer » of a failed merge opens the confirmation of the button, which is still there.
const merger = ref<{ ask: () => void } | null>(null);
const mark = computed(() => CARD_SOURCE_ICON[props.source.source]);
const noBranch = computed(() => props.source.copied && props.source.missing === "head" && props.source.missing_from === "default");
const warned = computed(() => props.source.missing === "base" || props.source.missing === "clone");
</script>

<template>
  <section class="card-repo" :data-repo="source.repository" :data-missing="source.missing || undefined" data-test="card-repo">
    <header class="card-repo__head">
      <UIcon :name="mark.icon" class="icon-m" :data-muted="mark.muted || undefined" :data-source="source.source" data-test="card-repo-source" />
      <b :title="source.repository || undefined">{{ source.repository_name || t("card.changes.instance") }}</b>
      <div v-if="source.pulls.length" class="card-repo__pulls" data-test="card-repo-pulls">
        <UDropdownMenu v-if="menu && read" :items="items" :content="{ align: 'start' }" :ui="{ content: 'card-pulls__list' }">
          <button ref="trigger" type="button" class="card-pulls__btn" :aria-label="t('card.changes.pullMenu', { repo: name, n: read.number, state: stateWord(read.state) })" :aria-disabled="busy ? 'true' : undefined" :data-busy="busy ? '' : undefined" data-test="card-repo-menu">
            <UIcon :name="CARD_PULL_ICON[read.state] ?? CARD_PULL_ICON.open!" class="icon-s pull-icon" :data-state="read.state || undefined" /><b class="num">#{{ read.number }}</b><span>{{ read.title }}</span><UIcon name="i-lucide-chevron-down" class="icon-s" />
          </button>
          <template #item="{ item }">
            <span class="card-pulls__opt"><UIcon :name="CARD_PULL_ICON[item.pull.state] ?? CARD_PULL_ICON.open!" class="icon-m pull-icon" :data-state="item.pull.state || undefined" /><b class="num">#{{ item.pull.number }}</b><span :title="item.pull.title">{{ item.pull.title }}</span><small v-if="item.pull.state">{{ stateWord(item.pull.state) }}</small><UIcon v-if="item.pull.read" name="i-lucide-check" class="icon-s card-pulls__tick" data-test="card-pulls-tick" /></span>
          </template>
        </UDropdownMenu>
        <div v-else class="segmented" role="group" :aria-label="t('card.changes.pullsOf', { repo: name })">
          <NuxtLink v-for="p in source.pulls" :key="p.artifact" :to="{ query: { ...route.query, pull: p.artifact } }" :title="tip(p)" :aria-current="p.read ? 'true' : undefined" :aria-disabled="busy ? 'true' : undefined" :data-busy="busy && p.read ? '' : undefined" :data-pull="p.artifact">
            <UIcon :name="CARD_PULL_ICON[p.state] ?? CARD_PULL_ICON.open!" class="segmented__icon" :data-state="p.state || undefined" /><span v-if="p.state" class="sr-only">{{ stateWord(p.state) }}, </span>#{{ p.number }}
          </NuxtLink>
        </div>
        <a v-if="read" :href="read.url" target="_blank" rel="noopener" class="card-repo__pull" :title="t('card.changes.pullOpen', { n: read.number })" :aria-label="t('card.changes.pullOpen', { n: read.number })" data-test="card-repo-pull"><UIcon name="i-lucide-external-link" class="icon-s" /></a>
      </div>
      <a v-else-if="source.pull && source.pull_state" :href="source.pull_url" target="_blank" rel="noopener" class="card-repo__pull" data-test="card-repo-pull"><UIcon name="i-lucide-git-pull-request" class="icon-s" />{{ t("card.changes.pull", { n: source.pull }) }}</a>
      <a v-else-if="source.pull" :href="source.pull_url" target="_blank" rel="noopener" class="card-repo__pull" data-unread="true" data-test="card-repo-pull">{{ t("card.changes.pullUnread", { n: source.pull }) }}</a>
      <CardPullMerge ref="merger" :merge="source.merge" :merging="merging" @merge="emit('merge', source.merge!.artifact)" />
      <code class="mono card-repo__refs">
        <span :data-missing="source.missing === 'base' || undefined" data-test="card-repo-base">{{ source.base }}</span><span v-if="source.stale" class="card-repo__stale" data-test="card-repo-stale"><UIcon name="i-lucide-clock-alert" class="icon-s" />{{ source.fetched_at ? t("card.changes.staleSince", { ago: ago(source.fetched_at, now) }) : t("card.changes.stale") }}</span> ← <span :data-missing="source.missing === 'head' || undefined" data-test="card-repo-head">{{ source.head }}</span>
      </code>
      <span v-if="source.runner_name" class="card-repo__copy" data-test="card-repo-runner"><UIcon name="i-lucide-laptop" class="icon-s" />{{ t("card.changes.atRunner", { name: source.runner_name }) }}</span>
      <span v-if="source.fetched_at && !source.stale" class="card-repo__copy" data-test="card-repo-read"><UIcon name="i-lucide-clock" class="icon-s" />{{ t("card.changes.readAgo", { ago: ago(source.fetched_at, now) }) }}</span>
      <span class="card-repo__n num" data-test="card-repo-counts">{{ source.files }} · <i class="card-add">+{{ source.added }}</i> <i class="card-del">−{{ source.removed }}</i></span>
    </header>
    <CardMergeFailure :merge="source.merge" :now="now" @retry="merger?.ask()" />
    <BaseNotice v-if="source.missing" :tone="warned ? 'warn' : undefined" :icon="warned ? 'i-lucide-triangle-alert' : 'i-lucide-info'" data-test="card-repo-notice">
      <span class="card-repo__why">
        <b v-if="noBranch && source.runner_name">{{ t("card.changes.missing.nothingPushed", { name: source.runner_name }) }}</b>
        <b v-else-if="noBranch">{{ t("card.changes.missing.noBranch") }}</b>
        <b v-else-if="source.missing === 'base'">{{ t("card.changes.missing.base", { name: source.base }) }}</b>
        <b v-else-if="source.missing === 'head'">{{ t("card.changes.missing.head", { name: source.head }) }}</b>
        <b v-else>{{ t("card.changes.missing.clone") }}</b>
        <small class="mono">{{ t("card.changes.looked", { where: source.looked.join(", ") }) }}</small>
        <small v-if="noBranch">{{ t("card.changes.fix.noBranch") }}</small>
        <small v-else-if="source.missing === 'clone'">{{ t("card.changes.fix.clone") }}</small>
        <small v-else-if="source.missing === 'head'">{{ t("card.changes.fix.head") }}</small>
        <small v-else-if="source.missing_from === 'declared'">{{ t("card.changes.fix.base.declared") }}</small>
        <small v-else-if="source.missing_from === 'pull'">{{ t("card.changes.fix.base.pull") }}</small>
        <small v-else-if="source.missing_from === 'parent'">{{ t("card.changes.fix.base.parent") }}</small>
        <small v-else>{{ t("card.changes.fix.base.default") }}</small>
      </span>
      <button type="button" class="card-repo__reread" data-test="card-repo-reread" @click="emit('reread')">{{ t("card.changes.reread") }}</button>
    </BaseNotice>
    <p v-else-if="!source.files" class="card-repo__none" data-test="card-repo-none">{{ t("card.changes.none") }}</p>
  </section>
</template>
