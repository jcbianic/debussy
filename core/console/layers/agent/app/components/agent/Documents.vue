<script setup lang="ts">
// The documents an agent keeps (`owns`, ADR 0068): each path it keeps with its mode, the Markdown documents under it, the document open
// (read as Markdown, or edited: the Director's edit is written straight in the file, and the agent is told at its next assignment), and
// a question to the agent, in general or about the document open (its text goes with it). Presenter: the page acts (useAgentDocuments,
// useAgentConversation).
import { askLabel, documentGroups, documentRelative, documentSize, lastEdit, modeHint, modeLabel } from "../../utils/agentDocuments.ts";
import type { DocumentList, DocumentRead } from "../../utils/agentDocuments";

const props = defineProps<{ list: DocumentList; doc: DocumentRead | null; editing: boolean; busy?: boolean; error?: string; canAsk: boolean }>();
const draft = defineModel<string>("draft", { default: "" });
const question = ref("");
const tongue = useTongue();
const OWNS = "owns";   // the words of the agent's file, said as they are written there
const CONVERSATION = "conversation = true";
const files = ref<File[]>([]);
const emit = defineEmits<{ open: [path: string]; edit: [on: boolean]; save: []; ask: [text: string, path: string, files: File[]] }>();
const groups = computed(() => documentGroups(props.list));
const ask = () => { if (question.value.trim() || files.value.length) { emit("ask", question.value.trim(), props.doc?.path ?? "", files.value); question.value = ""; files.value = []; } };
const { zone } = useFormat();
</script>

<template>
  <div class="agent-documents" data-test="agent-documents">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="agent-documents-error">{{ error }}</BaseNotice>
    <BaseEmpty v-if="!list.owns.length" data-test="agent-documents-none"><i18n-t keypath="agent.documents.none" tag="span"><template #owns><code>{{ OWNS }}</code></template></i18n-t></BaseEmpty>
    <div v-else class="agent-documents__layout">
      <nav class="agent-documents__list" :aria-label="$t('agent.documents.label')">
        <section v-for="g in groups" :key="g.owned.path" data-test="agent-documents-group">
          <h3 class="agent-costs__head">
            <code>{{ g.owned.path }}</code>
            <BasePill :title="modeHint(g.owned.mode, tongue)" data-test="agent-documents-mode">{{ modeLabel(g.owned.mode, tongue) }}</BasePill>
          </h3>
          <p v-if="!g.owned.present" class="agent-title" data-test="agent-documents-absent">{{ g.owned.where }}</p>
          <ul v-else-if="g.documents.length" class="agent-skill-catalogue" role="list">
            <li v-for="d in g.documents" :key="d.path" class="agent-skill-entry" data-test="agent-document">
              <button type="button" class="agent-skill-name" :aria-current="doc?.path === d.path" data-test="agent-document-open" @click="emit('open', d.path)">{{ documentRelative(d, g.owned) }}</button>
              <span class="agent-title">{{ documentSize(d.size, tongue) }}</span>
            </li>
          </ul>
          <p v-else class="agent-title">{{ $t('agent.documents.empty') }}</p>
        </section>
      </nav>
      <section class="agent-documents__reader" data-test="agent-documents-reader">
        <template v-if="doc">
          <header class="agent-documents__bar">
            <strong data-test="agent-document-name">{{ doc.name }}</strong>
            <code class="agent-title">{{ doc.path }}</code>
            <span v-if="lastEdit(doc.edits, zone, tongue)" class="agent-title" data-test="agent-document-edit">{{ lastEdit(doc.edits, zone, tongue) }}</span>
            <span class="agent-documents__acts">
              <template v-if="editing">
                <UButton size="xs" icon="i-lucide-save" :label="$t('agent.documents.save')" :disabled="busy" data-test="agent-document-save" @click="emit('save')" />
                <UButton size="xs" color="neutral" variant="outline" :label="$t('agent.documents.cancel')" :disabled="busy" data-test="agent-document-cancel" @click="emit('edit', false)" />
              </template>
              <template v-else>
                <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-pencil" :label="$t('agent.documents.edit')" data-test="agent-document-edit-open" @click="emit('edit', true)" />
                <UButton size="xs" color="neutral" variant="outline" :label="$t('agent.documents.close')" data-test="agent-document-close" @click="emit('open', '')" />
              </template>
            </span>
          </header>
          <UTextarea v-if="editing" v-model="draft" data-editor :rows="18" class="agent-documents__editor" :aria-label="$t('agent.documents.text')" data-test="agent-document-draft" />
          <BaseMarkdown v-else :text="doc.text" class="agent-instructions" data-test="agent-document-text" />
        </template>
        <BaseEmpty v-else data-test="agent-documents-pick">{{ $t('agent.documents.pick') }}</BaseEmpty>
      </section>
    </div>
    <div v-if="canAsk" class="agent-documents__ask" data-test="agent-documents-ask">
      <label class="agent-costs__head" for="agent-documents-question">{{ askLabel(doc, tongue) }}</label>
      <BaseComposer id="agent-documents-question" v-model="question" v-model:files="files" surface="agent-document" :label="$t('agent.documents.send')" icon="i-lucide-message-square" :busy="busy" class="agent-documents__question" :placeholder="doc ? $t('agent.documents.answerAbout') : $t('agent.documents.answer')" data-test="agent-documents-question" @submit="ask" />
    </div>
    <BaseNotice v-else tone="info" icon="i-lucide-info"><i18n-t keypath="agent.documents.noConversation" tag="span"><template #line><code>{{ CONVERSATION }}</code></template></i18n-t></BaseNotice>
  </div>
</template>
