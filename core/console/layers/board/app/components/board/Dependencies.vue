<script setup lang="ts">
// The tree of a board a library offers (ADR 0093, D5 c): its agents, then their skills, then their avatars, each once, with the instance's
// answer in a pill, the source at its version when it is to pull, where the board or an agent cites it, and why when it is unknown. An agent to
// pull shows what it grants whole, agent by agent and never summed up: every tool allowed (Bash among them), every tool refused, the paths it
// keeps, the commands it cites (those the CLI lacks marked) and its model. An unknown skill or avatar is reported, it blocks nothing. Presenter.
import type { BoardDependency } from "../../utils/boardLibrary";
import { tk } from "../../../../../app/utils/i18n.ts";

const props = defineProps<{ nodes: readonly BoardDependency[] }>();
const { t } = useI18n();
const label = useLabel();
const KINDS = [
  { kind: "agent", title: tk("board.library.kinds.agent") },
  { kind: "skill", title: tk("board.library.kinds.skill") },
  { kind: "avatar", title: tk("board.library.kinds.avatar") },
] as const;
const groups = computed(() => KINDS.map((k) => ({ ...k, nodes: props.nodes.filter((n) => n.kind === k.kind) })).filter((g) => g.nodes.length));
const list = (items: readonly string[] | undefined) => (items?.length ? items.join(", ") : t("board.library.emptyList"));
const command = (c: { command: string; options: string[] }) => (c.options.length ? `${c.command} ${c.options.join(" ")}` : c.command);
</script>

<template>
  <section class="board-tree" data-test="screen-dependencies">
    <p class="agent-title">{{ t("board.library.dependencies") }}</p>
    <p v-if="!groups.length">{{ t("board.library.emptyList") }}</p>
    <div v-for="g in groups" :key="g.kind" class="board-tree__group">
      <p class="board-tree__kind">{{ label(g.title, { n: g.nodes.length }) }}</p>
      <ul class="board-tree__nodes">
        <li v-for="n in g.nodes" :key="n.word" class="board-tree__node" data-test="dependency" :data-kind="n.kind">
          <div class="board-tree__head">
            <span class="mono board-tree__word">{{ n.word }}</span>
            <BasePill :tone="dependencyTone(n)">{{ label(dependencyAnswerKey(n)) }}</BasePill>
            <span v-if="n.source" class="mono board-tree__from">{{ n.source }}@{{ n.version }}</span>
          </div>
          <p class="board-tree__where">{{ t("board.library.neededBy") }} <span class="mono">{{ (n.needed_by ?? []).join(", ") }}</span></p>
          <p v-if="n.problem" class="board-tree__problem">
            {{ n.problem }}<template v-if="n.kind !== 'agent'"> · {{ t("board.library.notBlocking") }}</template>
          </p>
          <dl v-if="n.grants" class="template-screen__grants" data-test="dependency-grants">
            <dt>{{ t("board.library.allowed") }}</dt>
            <dd>
              <template v-if="n.grants.allowed_tools?.length">
                <span v-for="tool in n.grants.allowed_tools" :key="tool" class="mono board-tree__tool" data-test="dependency-tool">{{ tool }}</span>
              </template>
              <template v-else>{{ t("board.library.emptyList") }}</template>
            </dd>
            <dt>{{ t("board.library.denied") }}</dt><dd class="mono">{{ list(n.grants.disallowed_tools) }}</dd>
            <dt>{{ t("board.library.owns") }}</dt><dd class="mono">{{ list(n.grants.owns) }}</dd>
            <dt>{{ t("board.library.commands") }}</dt>
            <dd>
              <template v-if="n.grants.commands?.length">
                <span v-for="(c, i) in n.grants.commands" :key="i" class="template-screen__item template-screen__item--line">
                  <BasePill v-if="c.wrong" tone="bad" data-test="dependency-wrong"><span class="mono">{{ command(c) }}</span> · {{ c.wrong }}</BasePill>
                  <span v-else class="mono">{{ command(c) }}</span>
                </span>
              </template>
              <template v-else>{{ t("board.library.emptyList") }}</template>
            </dd>
            <dt>{{ t("board.library.model") }}</dt><dd>{{ [n.grants.model, n.grants.effort].filter(Boolean).join(" · ") || "—" }}</dd>
          </dl>
        </li>
      </ul>
    </div>
  </section>
</template>
