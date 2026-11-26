<script setup lang="ts">
// The screen of trust of a board (ADR 0093, D5): what pulling it would write and grant, read and written nowhere: its grammar read (name, states,
// types), a field for each of its repository slots (ADR 0093, D5 b: required, owner/name, labelled by its role; the button stays closed until each
// is named so), the tree of what it depends on (`Dependencies`: each agent, skill and avatar with the instance's answer, and the grants of each agent to
// pull; the button pulls the board and its N dependencies in one gesture, closed only by an unknown agent), what it grants as written (its
// `[[test]]` steps, which run in the repository, the command of each `server` it declares, and its routines, which open cards by themselves), then the file whole, which is what a pull
// writes. Presenter: the page pulls (it holds the word, the source and the version); the screen holds what is typed in the slots, and emits it.
import type { BoardPreview } from "../../utils/boardLibrary";

const props = defineProps<{ screen: BoardPreview | null; busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ pull: [repositories: Record<string, string>] }>();
const { t } = useI18n();
const named = ref<Record<string, string>>({});
watch(() => props.screen, () => { named.value = {}; });
const slots = computed(() => props.screen?.slots ?? []);
const wrong = (id: string) => !!named.value[id]?.trim() && !slotValid(named.value[id]!);
const missing = computed(() => (props.screen ? blockingAgents(props.screen) : []));
const blocked = computed(() => !props.screen || boardScreenBlocked(props.screen) || !slotsReady(slots.value, named.value));
const count = computed(() => (props.screen ? toPull(props.screen).length : 0));
const list = (items: readonly string[]) => (items.length ? items.join(", ") : t("board.library.emptyList"));
</script>

<template>
  <BaseFormDialog v-if="screen" v-model:open="open" :title="t('board.library.screenTitle', { word: screen.word })" :submit="t('board.library.pullTree', count)"
                  :busy="busy" :error="error" :ready="!blocked" @submit="$emit('pull', { ...named })">
    <div class="template-screen board-screen" data-test="board-screen">
      <p class="agent-title">{{ t("board.library.from", { word: screen.word, source: screen.source, version: screen.version }) }}</p>
      <dl class="template-screen__grants">
        <dt>{{ t("board.library.name") }}</dt><dd>{{ screen.name }}</dd>
        <dt>{{ t("board.library.states") }}</dt><dd class="mono">{{ list(screen.states) }}</dd>
        <dt>{{ t("board.library.types") }}</dt><dd class="mono">{{ list(screen.types) }}</dd>
      </dl>
      <section v-if="slots.length" class="form-stack" data-test="screen-slots">
        <p class="agent-title">{{ t("board.library.slots") }}</p>
        <UFormField v-for="s in slots" :key="s.id" :label="slotLabel(s)" required :help="s.default ? t('board.library.slotDefault') : t('board.library.slotOther')"
                    :error="wrong(s.id) ? t('board.library.slotWrong') : false" data-test="screen-slot">
          <UInput v-model="named[s.id]" class="field-wide mono" autocomplete="off" spellcheck="false" />
        </UFormField>
      </section>
      <BoardDependencies :nodes="screen.dependencies" />
      <UAlert v-if="missing.length" color="error" variant="subtle" data-test="screen-blocked"
              :title="t('board.library.blocked', { names: missing.map((n) => n.word).join(', ') }, missing.length)" />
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
        <dt>{{ t("board.library.recipes") }}</dt>
        <dd>
          <template v-if="screen.recipes.length">
            <span v-for="r in screen.recipes" :key="r.id" class="template-screen__item template-screen__item--line" data-test="screen-recipe">
              <span class="mono">{{ r.id }} : {{ r.argv.join(" ") }}</span><template v-if="r.cwd"> · {{ t("board.library.cwd", { cwd: r.cwd }) }}</template><template v-if="r.repository"> · {{ r.repository }}</template><template v-if="r.ready"> · {{ t("board.library.recipeReady", { n: r.ready }) }}</template> · {{ t("board.library.recipeCitedBy", { by: r.cited_by.map((u) => `${u.type}/${u.artifact}`).join(", ") }) }}
            </span>
          </template>
          <template v-else>{{ t("board.library.emptyList") }}</template>
        </dd>
        <dt>{{ t("board.library.servers") }}</dt>
        <dd>
          <template v-if="screen.servers.length">
            <span v-for="v in screen.servers" :key="`${v.type}/${v.artifact}`" class="template-screen__item template-screen__item--line" data-test="screen-server">
              <span class="mono">{{ v.type }}/{{ v.artifact }} : {{ v.argv.join(" ") }}</span><template v-if="v.cwd"> · {{ t("board.library.cwd", { cwd: v.cwd }) }}</template><template v-if="v.repository"> · {{ v.repository }}</template>
            </span>
          </template>
          <template v-else>{{ t("board.library.noServer") }}</template>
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
