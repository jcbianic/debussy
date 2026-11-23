<script setup lang="ts">
// The screen of trust of a board (ADR 0093, D5): what pulling it would write and grant, read and written nowhere: its grammar read (name, states,
// types), each post and the instance's answer for its agent (those it lacks marked, with a way to them: the pull is closed while one is missing,
// nothing is pulled in cascade), what it grants as written (its `[[test]]` steps, which run in the repository, and its routines, which open cards by
// themselves), then the file whole, which is what a pull writes. Presenter: the page pulls (it holds the word, the source and the version).
import type { BoardPreview } from "../../utils/boardLibrary";

const props = defineProps<{ screen: BoardPreview | null; busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ pull: [] }>();
const { t } = useI18n();
const label = useLabel();
const missing = computed(() => (props.screen ? missingAgents(props.screen) : []));
const blocked = computed(() => !props.screen || boardScreenBlocked(props.screen));
const list = (items: readonly string[]) => (items.length ? items.join(", ") : t("board.library.emptyList"));
</script>

<template>
  <BaseFormDialog v-if="screen" v-model:open="open" :title="t('board.library.screenTitle', { word: screen.word })" :submit="t('board.library.pull')"
                  :busy="busy" :error="error" :ready="!blocked" @submit="$emit('pull')">
    <div class="template-screen" data-test="board-screen">
      <p class="agent-title">{{ t("board.library.from", { word: screen.word, source: screen.source, version: screen.version }) }}</p>
      <dl class="template-screen__grants">
        <dt>{{ t("board.library.name") }}</dt><dd>{{ screen.name }}</dd>
        <dt>{{ t("board.library.states") }}</dt><dd class="mono">{{ list(screen.states) }}</dd>
        <dt>{{ t("board.library.types") }}</dt><dd class="mono">{{ list(screen.types) }}</dd>
        <dt>{{ t("board.library.posts") }}</dt>
        <dd>
          <template v-if="screen.posts.length">
            <span v-for="p in screen.posts" :key="p.place" class="template-screen__item template-screen__item--line" data-test="screen-post">
              <BasePill v-if="p.answer === 'à tirer' || p.answer === 'inconnu'" tone="warn" data-test="screen-missing">
                <span class="mono">{{ p.place }} · {{ p.agent }}</span> · {{ label(postAnswerKey(p)) }}<template v-if="p.source"> · {{ p.source }}</template>
              </BasePill>
              <span v-else><span class="mono">{{ p.place }} · {{ p.agent }}</span> · {{ label(postAnswerKey(p)) }}</span>
            </span>
          </template>
          <template v-else>{{ t("board.library.emptyList") }}</template>
        </dd>
      </dl>
      <template v-if="missing.length">
        <UAlert color="error" variant="subtle" :title="t('board.library.blocked')" data-test="screen-blocked" />
        <NuxtLink :to="AGENTS_LIBRARY" data-test="screen-agents-link">{{ t("board.library.agentsLink") }}</NuxtLink>
      </template>
      <p class="agent-title">{{ t("board.library.grants") }}</p>
      <dl class="template-screen__grants" data-test="screen-grants">
        <dt>{{ t("board.library.tests") }}</dt>
        <dd>
          <template v-if="screen.tests.length">
            <span v-for="s in screen.tests" :key="s.id" class="template-screen__item template-screen__item--line" data-test="screen-test">
              <span class="mono">{{ s.id }} : {{ s.argv.join(" ") }}</span><template v-if="s.cwd"> · {{ t("board.library.cwd", { cwd: s.cwd }) }}</template><template v-if="s.heavy"> · {{ t("board.library.heavy") }}</template>
            </span>
          </template>
          <template v-else>{{ t("board.library.emptyList") }}</template>
        </dd>
        <dt>{{ t("board.library.routines") }}</dt>
        <dd>
          <template v-if="screen.routines.length">
            <span v-for="r in screen.routines" :key="r.id" class="template-screen__item template-screen__item--line" data-test="screen-routine">
              <span class="mono">{{ r.id }}</span> · {{ t("board.library.every", { n: r.every }) }} · {{ r.title }}
            </span>
          </template>
          <template v-else>{{ t("board.library.emptyList") }}</template>
        </dd>
      </dl>
      <p class="agent-title">{{ t("board.library.file") }}</p>
      <pre class="template-screen__text mono" data-test="screen-text">{{ screen.text }}</pre>
    </div>
  </BaseFormDialog>
</template>
