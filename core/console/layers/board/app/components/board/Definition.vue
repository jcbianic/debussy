<script setup lang="ts">
// The board's definition, to edit: the TOML text of its file, which the gateway checks whole when it is saved. A mistake is refused with
// its place (« states[2].from : … ») and changes nothing: the board stays on its active definition. Why the file does not read, unless
// it is the active definition (then it is the board's own problem, which the page says). Presenter: the page holds the draft (v-model)
// and saves it. Its file is shown by its folder: the name of the file is the board's id, which is not read (card 87), the whole path is in the tooltip. Its hint sums up the grammar of core/domain/debussy/board/model.py, in the reader's language; Definition.test.ts holds it to it.
import type { BoardFile } from "../../utils/boards";

const props = defineProps<{ file: BoardFile; busy: boolean; failure: string; dirty: boolean; cursor?: { line: number; at: number } | null }>();
const draft = defineModel<string>({ required: true });
// A line asked for (`cursor`: the workflow's way to a state's place in the text) is selected in the editor and brought into view.
const root = useTemplateRef<HTMLElement>("root");
// At the mounting too (`immediate`): a link from the view opens the file mode with the line already asked for.
watch(() => props.cursor, async (c) => {
  await nextTick();   // at the mounting, the editor is not drawn yet
  const box = root.value?.querySelector("textarea");
  const span = c && boardLineSpan(draft.value, c.line);
  if (!box || !span) return;
  box.focus();
  box.setSelectionRange(span[0], span[1]);
  box.scrollTop = Math.max(0, c.line - 3) * (parseFloat(getComputedStyle(box).lineHeight) || 20);
}, { immediate: true });
defineEmits<{ save: []; reset: [] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section ref="root" class="board-definition" data-test="board-definition">
    <p class="board-definition__file"><code :title="file.path">{{ file.path.replace(/[^/]+$/, "") }}</code> — {{ boardFileText(file, tongue) }}</p>
    <BaseNotice v-if="file.problem && file.status !== 'same'" tone="bad" icon="i-lucide-file-warning" data-test="board-file-problem">{{ file.problem }}</BaseNotice>
    <form class="form-stack form-stack--start" @submit.prevent="$emit('save')">
      <UTextarea v-model="draft" data-editor data-no-extension class="field-wide board-editor" :rows="24" spellcheck="false" :aria-label="t('board.definition.label')" data-test="board-editor" />
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-save-error">{{ failure }}</BaseNotice>
      <div class="board-definition__actions">
        <UButton type="submit" :label="t('board.definition.save')" icon="i-lucide-save" :loading="busy" :disabled="!dirty" data-test="board-save" />
        <UButton color="neutral" variant="ghost" :label="t('board.definition.reset')" :disabled="!dirty" @click="$emit('reset')" />
      </div>
    </form>
    <details class="board-grammar">
      <summary>{{ t('board.definition.grammarTitle') }}</summary>
      <pre>{{ t('board.definition.grammar') }}</pre>
    </details>
  </section>
</template>
