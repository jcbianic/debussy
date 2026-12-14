<script setup lang="ts">
// The section Postes: a legend of how many posts of each kind the board names, then a card per agent that holds a post (its face, its name linked to its page,
// its role) with a pastille per post held. Presenter: the model says who holds what, in keys; the tongue writes them.
import type { BoardView } from "../../utils/boards";
import type { BoardRecruit } from "../../utils/boardTeam";
import { boardPostHolders, boardPostTally, type BoardSay } from "../../utils/boardSettings.ts";

const props = defineProps<{ board: BoardView; recruits: readonly Pick<BoardRecruit, "agent" | "agent_name" | "has_face" | "title" | "description">[] }>();
const { t } = useI18n();
const label = useLabel();
const say = (s: BoardSay) => label(s.key, { ...(s.n === undefined ? {} : { n: s.n }), ...s.params }, s.n ?? 1);
const legend = computed(() => boardPostTally(props.board));
const holders = computed(() => boardPostHolders(props.board, props.recruits));
</script>

<template>
  <p v-if="!holders.length" class="board-settings__none" data-test="board-settings-none"><b>{{ t("board.settings.undeclared") }}</b> {{ t("board.settings.none.posts") }}</p>
  <template v-else>
    <ul class="board-posts__legend" data-test="board-posts-legend">
      <li v-for="s in legend" :key="s.icon"><UIcon :name="s.icon!" class="icon-s" aria-hidden="true" />{{ say(s) }}</li>
    </ul>
    <ul class="board-posts__grid">
      <li v-for="h in holders" :key="h.recruit.agent" class="board-post-holder" data-test="board-post-holder">
        <BasePersonaFace :persona="{ id: h.recruit.agent, name: h.recruit.agent_name, has_face: h.recruit.has_face }" size="sm" />
        <div class="board-post-holder__who">
          <NuxtLink :to="agentPath(h.recruit.agent)" class="board-link">{{ h.recruit.agent_name }}</NuxtLink>
          <BaseRole :title="h.recruit.title" :description="h.recruit.description" />
        </div>
        <ul class="board-post-holder__chips">
          <li v-for="(p, i) in h.posts" :key="i" class="board-post-chip" :title="say(p.full)" :data-kind="p.kind" data-test="board-post-chip">
            <UIcon :name="p.icon" class="icon-s" aria-hidden="true" />
            <span aria-hidden="true">{{ typeof p.short === "string" ? p.short : say(p.short) }}</span>
            <span class="sr-only">{{ say(p.full) }}</span>
          </li>
        </ul>
      </li>
    </ul>
  </template>
</template>
