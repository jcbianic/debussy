<script setup lang="ts">
import type { Persona } from "~/utils/persona";
import type { InstanceSession } from "../../utils/instance";

const props = withDefaults(defineProps<{ sessions: readonly InstanceSession[]; busy: boolean; failure: string; clock: () => number; steward?: Persona | null; evolve?: boolean }>(), { evolve: false, steward: null });   // `evolve`: the instance has a board of its own to receive a request (ADR 0101)
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ start: []; evolve: [] }>();
const { t } = useI18n();
const { ago } = useFormat();
const named = computed(() => {   // the persona, then the role; a steward its file does not name is its role alone, never its id
  const role = props.steward?.title || t("instance.steward");
  const name = props.steward?.name;
  return name && name !== role && name !== props.steward!.id ? `${name} · ${role}` : role;
});
const ages = computed<string[]>((before) => keepSame(before, props.sessions.map((s) => ago(s.ended_at ?? s.started_at, props.clock()))));   // from the page's clock: a tick redraws only an age it changed
</script>

<template>
  <section id="instance-sessions" class="instance-panel instance-panel--wide" data-test="instance-sessions">
    <header class="instance-panel__head"><h2>{{ named }}</h2><BasePill v-if="sessions.length" outline>{{ sessions.length }}</BasePill>
      <UButton v-if="evolve" size="sm" color="neutral" variant="outline" icon="i-lucide-sprout" :label="t('instance.sessions.evolve')" data-test="instance-evolve" @click="$emit('evolve')" />
    </header>
    <template v-if="!sessions.length">
      <p class="instance-panel__text" data-test="instance-sessions-none">{{ t("instance.sessions.none") }}</p>
      <p class="instance-panel__hint">{{ t("instance.sessions.text") }}</p>
    </template>
    <ul v-else class="instance-sessions">
      <li v-for="(s, i) in sessions" :key="s.id" data-test="instance-session-row">
        <NuxtLink :to="sessionPath(s)" class="instance-sessions__link">
          <b>{{ s.title || s.name }}</b>
          <span class="instance-sessions__meta"><span class="mono">{{ s.name }}</span> · {{ ages[i] }}<template v-if="s.pending"> · {{ t("instance.sessions.pending", { n: s.pending }) }}</template></span>
        </NuxtLink>
        <SessionStatus :status="s.status" />
      </li>
    </ul>
    <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" :label="t('instance.sessions.new')"
                  :placeholder="t('instance.sessions.placeholder')" :aria-label="t('instance.sessions.aria')"
                  optional data-test="instance-session-new" @submit="$emit('start')" />
  </section>
</template>
