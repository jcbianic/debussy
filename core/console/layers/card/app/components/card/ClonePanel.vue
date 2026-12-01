<script setup lang="ts">
// The panel of a branch of the clone: what the tree's leaf has no room for. Its worktree (path, copiable, state), its last commit, its distance to
// the trunk, its upstream, the card that aims at it with its pull request, and the sessions alive on it. Presenter: it reads one `CloneBranch`
// and decides nothing; the page opens it, closes it and copies (a bottom sheet on a phone, which is the CSS's).
import { cloneWorktree, type CloneBranch } from "../../utils/cardClone.ts";

const props = defineProps<{ branch: CloneBranch; trunk: string; now: number; readAt: string; fetched: string }>();
const emit = defineEmits<{ close: []; copy: [path: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago, shortTime } = useFormat();
const worktree = computed(() => (props.branch.state ? cloneWorktree(props.branch.state, tongue.value) : null));
</script>

<template>
  <aside class="clone-panel" :aria-label="t('card.clone.panel.title')" data-test="clone-panel">
    <header class="clone-panel__head">
      <h2><UIcon :name="branch.worktree ? 'i-lucide-folder' : 'i-lucide-git-branch'" class="icon-s" /><code :title="branch.name">{{ branch.name }}</code></h2>
      <button type="button" class="clone-panel__close" :title="t('card.clone.panel.close')" :aria-label="t('card.clone.panel.close')" data-test="panel-close" @click="emit('close')">
        <UIcon name="i-lucide-x" class="icon-s" />
      </button>
    </header>
    <dl class="clone-panel__facts">
      <div data-test="panel-worktree">
        <dt>{{ t("card.clone.panel.worktree") }}</dt>
        <dd v-if="branch.worktree">
          <span v-if="worktree" class="clone-panel__state" :data-tone="worktree.tone" :title="worktree.text" data-test="panel-state">{{ worktree.glyph }}</span>
          <code class="clone-panel__path" data-test="panel-path">{{ branch.worktree }}</code>
          <button v-if="!branch.state?.missing" type="button" class="clone-copy" :title="t('card.clone.copyPath')" :aria-label="t('card.clone.copyPath')" data-test="panel-copy" @click="emit('copy', branch.worktree)">
            <UIcon name="i-lucide-copy" class="icon-s" />
          </button>
          <span v-if="branch.state?.missing" class="clone-panel__note">{{ t("card.clone.panel.lostWorktree") }}</span>
          <span v-else-if="worktree && branch.state?.answered" class="clone-panel__note">{{ worktree.text }}</span>
        </dd>
        <dd v-else class="clone-panel__none">{{ t("card.clone.panel.noWorktree") }}</dd>
      </div>
      <div data-test="panel-commit">
        <dt>{{ t("card.clone.panel.commit") }}</dt>
        <dd><code>{{ branch.commit }}</code><span class="clone-panel__subject">{{ branch.subject }}</span><time :datetime="branch.committed_at">{{ ago(branch.committed_at, now) }}</time></dd>
      </div>
      <div data-test="panel-against">
        <dt>{{ t("card.clone.panel.against", { trunk }) }}</dt>
        <dd>
          <span class="clone-panel__ind" data-tone="info">↑{{ branch.ahead }}</span>{{ t("card.clone.panel.aheadWord") }}
          <span class="clone-panel__ind" data-tone="warn">↓{{ branch.behind }}</span>{{ t("card.clone.panel.behindWord") }}
        </dd>
      </div>
      <div data-test="panel-upstream">
        <dt>{{ t("card.clone.panel.upstream") }}</dt>
        <dd v-if="!branch.upstream" class="clone-panel__none">{{ t("card.clone.panel.noUpstream") }}</dd>
        <dd v-else>
          <code>{{ branch.upstream }}</code>
          <span v-if="branch.gone" data-tone="bad">{{ t("card.clone.panel.goneUpstream") }}</span>
          <span v-else-if="branch.unpushed" data-tone="info">⇡ {{ t("card.clone.panel.toPush", { n: branch.unpushed }) }}</span>
          <span v-else class="clone-panel__note">{{ t("card.clone.panel.pushed") }}</span>
        </dd>
      </div>
    </dl>
    <p class="clone-panel__foot">{{ t("card.clone.panel.measured", { when: fetched }) }}</p>
    <section v-if="branch.card" class="clone-panel__card">
      <dl class="clone-panel__facts">
        <div>
          <dt>{{ t("card.clone.panel.card") }}</dt>
          <dd><NuxtLink :to="cardPath({ id: branch.card })" data-test="panel-card">#{{ branch.card }} {{ branch.card_title }}</NuxtLink></dd>
        </div>
        <div data-test="panel-pull">
          <dt>{{ t("card.clone.panel.pull") }}</dt>
          <dd v-if="branch.pull_url"><a :href="branch.pull_url" target="_blank" rel="noopener noreferrer" data-test="panel-pull-link">{{ t("card.clone.panel.pullOpen") }}</a></dd>
          <dd v-else class="clone-panel__none">{{ t("card.clone.panel.noPull") }}</dd>
        </div>
      </dl>
      <div data-test="panel-sessions">
        <ul v-if="branch.sessions.length" class="clone-panel__sessions" :aria-label="t('card.clone.panel.sessions')">
          <li v-for="s in branch.sessions" :key="s.id" :data-held="s.status === 'held' || undefined" data-test="panel-session"><SessionLink :session="s" /></li>
        </ul>
        <p v-else class="clone-panel__note">{{ t("card.clone.panel.noSessions") }}</p>
      </div>
    </section>
    <p v-else class="clone-panel__note" data-test="panel-nocard">{{ t("card.clone.panel.noCard") }}</p>
    <p class="clone-panel__foot">{{ t("card.clone.panel.readAt", { time: shortTime(readAt) }) }}</p>
  </aside>
</template>
