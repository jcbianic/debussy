<script setup lang="ts">
import type { InstructionsCommit } from "../../utils/agentInstructions";
// The instructions of an agent: read as Markdown, or edited as the raw text of its file. Saving (Enregistrer, ⌘↵) stays
// greyed until the text changed; leaving a changed draft asks first; a file that moved meanwhile is a conflict, seen as a gap, from which
// the Director restarts on the new version with the draft kept (there is no « overwrite »). After a write the commit is told as the file says it (written, committing, committed with its hash to copy, failed with why and a retry).
// Presenter: the page acts (useAgentInstructions).
const props = defineProps<{ text: string; editing: boolean; dirty: boolean; conflict: boolean; gap: readonly string[]; commit: InstructionsCommit | null; asking: boolean; busy?: boolean; error?: string }>();
const draft = defineModel<string>("draft", { default: "" });
const message = defineModel<string>("message", { default: "" });
const emit = defineEmits<{ edit: []; save: []; cancel: []; abandon: []; keep: []; restart: []; retry: []; copy: [hash: string] }>();
const seeing = ref(false);
const save = () => { if (props.dirty && !props.busy) emit("save"); };
const onKey = (e: KeyboardEvent) => {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); save(); }
  else if (e.key === "Escape") { e.preventDefault(); emit("cancel"); }
};
watch(() => props.conflict, (on) => { if (!on) seeing.value = false; });
</script>

<template>
  <div class="agent-instructions-edit" data-test="agent-instructions-view">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="agent-instructions-error">{{ $t('agent.instructions.notWritten', { why: error }) }}</BaseNotice>
    <BaseNotice v-if="conflict" tone="warn" icon="i-lucide-triangle-alert" data-test="agent-instructions-conflict">
      <span>{{ $t('agent.instructions.conflict') }}</span>
      <UButton size="xs" color="neutral" variant="outline" :label="$t('agent.instructions.see')" data-test="agent-instructions-see" @click="seeing = !seeing" />
      <UButton size="xs" icon="i-lucide-refresh-cw" :label="$t('agent.instructions.restart')" data-test="agent-instructions-restart" @click="emit('restart')" />
    </BaseNotice>
    <BaseDiff v-if="conflict && seeing" :lines="gap" data-test="agent-instructions-gap" />
    <template v-if="editing">
      <BaseNotice v-if="asking" tone="warn" icon="i-lucide-circle-help" data-test="agent-instructions-abandon">
        <span>{{ $t('agent.instructions.abandon') }}</span>
        <UButton size="xs" color="error" variant="outline" :label="$t('agent.instructions.abandonYes')" data-test="agent-instructions-abandon-yes" @click="emit('abandon')" />
        <UButton size="xs" color="neutral" variant="outline" :label="$t('agent.instructions.abandonNo')" data-test="agent-instructions-abandon-no" @click="emit('keep')" />
      </BaseNotice>
      <UTextarea v-model="draft" data-editor :rows="22" class="agent-documents__editor" :aria-label="$t('agent.instructions.text')" data-test="agent-instructions-draft" @keydown="onKey" />
      <UInput v-model="message" size="sm" :placeholder="$t('agent.instructions.message')" :aria-label="$t('agent.instructions.message')" data-test="agent-instructions-message" />
      <span class="agent-documents__acts">
        <UButton size="xs" icon="i-lucide-save" :label="$t('agent.instructions.save')" :disabled="!dirty || busy" data-test="agent-instructions-save" @click="save" />
        <UButton size="xs" color="neutral" variant="outline" :label="$t('agent.instructions.cancel')" :disabled="busy" data-test="agent-instructions-cancel" @click="emit('cancel')" />
      </span>
    </template>
    <template v-else>
      <span class="agent-documents__acts">
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-pencil" :label="$t('agent.instructions.edit')" :disabled="busy" data-test="agent-instructions-edit" @click="emit('edit')" />
      </span>
      <span v-if="commit" class="agent-documents__acts" :data-state="commit.state" data-test="agent-instructions-commit">
        <span v-if="commit.state === 'written'" class="agent-title" data-test="agent-instructions-written">{{ $t('agent.instructions.written') }}</span>
        <span v-else-if="commit.state === 'committing'" class="agent-title" data-test="agent-instructions-committing">{{ $t('agent.instructions.committing') }}</span>
        <span v-else-if="commit.state === 'committed'" class="agent-title" data-test="agent-instructions-committed">
          {{ $t('agent.instructions.committed') }} · <button type="button" class="copy-id" :title="$t('agent.instructions.copyHash')" data-test="agent-instructions-hash" @click="emit('copy', commit.hash)"><code>{{ commit.hash }}</code></button>
        </span>
        <BaseNotice v-else tone="warn" icon="i-lucide-triangle-alert" data-test="agent-instructions-failed">{{ $t('agent.instructions.notCommitted', { why: commit.why }) }}</BaseNotice>
        <UButton v-if="commit.state === 'written' || commit.state === 'failed'" size="xs" color="neutral" variant="outline" icon="i-lucide-rotate-cw" :label="$t('agent.instructions.retry')" :disabled="busy" data-test="agent-instructions-retry" @click="emit('retry')" />
      </span>
      <BaseMarkdown v-if="text" :text="text" class="agent-instructions" data-test="agent-instructions" />
      <BaseEmpty v-else data-test="agent-instructions-none">{{ $t('agent.page.noInstructions') }}</BaseEmpty>
    </template>
    <p class="agent-title" data-test="agent-instructions-effect">{{ $t('agent.instructions.effect') }}</p>
  </div>
</template>
