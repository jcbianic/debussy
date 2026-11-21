<script setup lang="ts">
// The instance's sessions, one per subject, the newest first: each leads to its session page, where the conversation is held full
// width. A new one starts with the instance's brief, then what the Director writes here (optional), and the page opens it.
import type { InstanceSession } from "../../utils/instance";

defineProps<{ sessions: readonly InstanceSession[]; busy: boolean; failure: string; now: number }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ start: [] }>();
</script>

<template>
  <section id="instance-sessions" class="instance-panel instance-panel--wide" data-test="instance-sessions">
    <header class="instance-panel__head"><h2>Sessions de l'instance</h2><BasePill v-if="sessions.length" outline>{{ sessions.length }}</BasePill></header>
    <p v-if="!sessions.length" class="instance-panel__text">
      Une session par sujet, dans le dossier de l'instance : elle la met en place avec vous (sa définition, son README, son CLAUDE.md,
      l'accès au Product) et redémarre Debussy quand sa définition a changé. Vous lui parlez sur sa page.
    </p>
    <ul v-else class="instance-sessions">
      <li v-for="s in sessions" :key="s.id" data-test="instance-session-row">
        <NuxtLink :to="sessionPath(s)" class="instance-sessions__link">
          <b>{{ s.title || s.name }}</b>
          <span class="instance-sessions__meta"><span class="mono">{{ s.name }}</span> · {{ ago(s.ended_at ?? s.started_at, now) }}<template v-if="s.pending"> · +{{ s.pending }} en attente</template></span>
        </NuxtLink>
        <BasePill :tone="s.status === 'running' || s.status === 'starting' ? 'active' : s.status === 'failed' || s.status === 'lost' ? 'bad' : undefined" outline>{{ s.status }}</BasePill>
      </li>
    </ul>
    <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" label="Nouvelle session"
                  placeholder="Le sujet de la nouvelle session (facultatif)…" aria-label="Sujet d'une nouvelle session de l'instance"
                  optional data-test="instance-session-new" @submit="$emit('start')" />
  </section>
</template>
