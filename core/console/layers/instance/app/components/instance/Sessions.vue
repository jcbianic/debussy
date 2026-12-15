<script setup lang="ts">
// The instance's sessions, one per subject, the newest first: each leads to its session page, where the conversation is held full
// width. A new one starts with the instance's brief, then what the Director writes here (optional), and the page opens it.
import type { InstanceSession } from "../../utils/instance";

const props = withDefaults(defineProps<{ sessions: readonly InstanceSession[]; busy: boolean; failure: string; clock: () => number; evolve?: boolean }>(), { evolve: false });   // `evolve`: the instance has a board of its own to receive a request (ADR 0101)
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ start: []; evolve: [] }>();
const { t } = useI18n();
const { ago } = useFormat();
const ages = computed<string[]>((before) => keepSame(before, props.sessions.map((s) => ago(s.ended_at ?? s.started_at, props.clock()))));   // from the page's clock: a tick redraws only an age it changed
</script>

<template>
  <section id="instance-sessions" class="instance-panel instance-panel--wide" data-test="instance-sessions">
    <header class="instance-panel__head"><h2>{{ t("instance.sessions.title") }}</h2><BasePill v-if="sessions.length" outline>{{ sessions.length }}</BasePill>
      <UButton v-if="evolve" size="sm" color="neutral" variant="outline" icon="i-lucide-sprout" :label="t('instance.sessions.evolve')" data-test="instance-evolve" @click="$emit('evolve')" />
    </header>
    <p v-if="!sessions.length" class="instance-panel__text">{{ t("instance.sessions.text") }}</p>
    <ul v-else class="instance-sessions">
      <li v-for="(s, i) in sessions" :key="s.id" data-test="instance-session-row">
        <NuxtLink :to="sessionPath(s)" class="instance-sessions__link">
          <b>{{ s.title || s.name }}</b>
          <span class="instance-sessions__meta"><span class="mono">{{ s.name }}</span> · {{ ages[i] }}<template v-if="s.pending"> · {{ t("instance.sessions.pending", { n: s.pending }) }}</template></span>
        </NuxtLink>
        <BasePill :tone="s.status === 'running' || s.status === 'starting' ? 'active' : s.status === 'failed' || s.status === 'lost' ? 'bad' : undefined" outline>{{ s.status }}</BasePill>
      </li>
    </ul>
    <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" :label="t('instance.sessions.new')"
                  :placeholder="t('instance.sessions.placeholder')" :aria-label="t('instance.sessions.aria')"
                  optional data-test="instance-session-new" @submit="$emit('start')" />
  </section>
</template>
