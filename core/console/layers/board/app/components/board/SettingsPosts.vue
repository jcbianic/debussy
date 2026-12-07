<script setup lang="ts">
// The section Postes: who holds each post the board's file names (its Board Steward, a Stage Steward per state, its Task Steward, a Handler per type), by the
// holder's name and a link to its page, then the team: each recruit that holds a post, with the posts as the brick labels them. Presenter.
import type { BoardView } from "../../utils/boards";
import type { BoardRecruit } from "../../utils/boardTeam";

const props = defineProps<{ board: BoardView; recruits: readonly Pick<BoardRecruit, "agent" | "agent_name" | "posts" | "title" | "description">[] }>();
const { t } = useI18n();
const posts = computed(() => [
  ...(props.board.steward ? [{ key: "board", kind: t("board.settings.posts.board"), post: props.board.steward }] : []),
  ...props.board.states.filter((s) => s.steward).map((s) => ({ key: `stage-${s.id}`, kind: t("board.settings.posts.stage", { name: s.label || s.id }), post: s.steward! })),
  ...(props.board.watch ? [{ key: "task", kind: t("board.settings.posts.task"), post: props.board.watch.steward }] : []),
  ...props.board.types.filter((x) => x.handler).map((x) => ({ key: `handler-${x.id}`, kind: t("board.settings.posts.handler", { name: x.label || x.id }), post: x.handler! })),
]);
const holders = computed(() => props.recruits.filter((r) => r.posts.length));
</script>

<template>
  <p v-if="!posts.length" class="board-settings__none" data-test="board-settings-none"><b>{{ t("board.settings.undeclared") }}</b> {{ t("board.settings.none.posts") }}</p>
  <dl v-else class="board-settings__rows">
    <div v-for="p in posts" :key="p.key" class="board-setting" data-test="board-post">
      <dt>{{ p.kind }}</dt>
      <dd><NuxtLink :to="agentPath(p.post.agent)" class="board-link">{{ p.post.agent_name }}</NuxtLink></dd>
    </div>
  </dl>
  <template v-if="holders.length">
    <h4 class="board-settings__sub">{{ t("board.settings.posts.team") }}</h4>
    <ul class="board-agents" data-test="board-team">
      <li v-for="r in holders" :key="r.agent">
        <NuxtLink :to="agentPath(r.agent)" class="board-link">{{ r.agent_name }}</NuxtLink>
        <BaseRole :title="r.title" :description="r.description" />
        <small>{{ r.posts.join(", ") }}</small>
      </li>
    </ul>
  </template>
</template>
