<script setup lang="ts">
import type { BoardFile } from "../../utils/boards";

const props = defineProps<{ file: BoardFile; busy: boolean; failure: string; dirty: boolean; cursor?: { line: number; at: number } | null }>();
const draft = defineModel<string>({ required: true });
const root = useTemplateRef<HTMLElement>("root");
watch(() => props.cursor, async (c) => {
  await nextTick();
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
