<script setup lang="ts">
// The instance master's panel, under its pill: the instance's subjects, the newest first, each leading to its session page, and a new
// subject to start (its page then opens). Before the first one, it says that a subject makes the master born. A presenter.
import type { InstanceSession } from "../../utils/instance";

defineProps<{ sessions: readonly InstanceSession[]; busy: boolean; failure: string; now: number }>();
const draft = defineModel<string>({ required: true });
defineEmits<{ start: []; close: [] }>();
</script>

<template>
  <div class="instance-pop instance-master__pop" data-test="master-pop">
    <p v-if="!sessions.length" class="instance-pop__text" data-test="master-none">
      L'Instance Master naît avec le premier sujet : ouvrez-en un, il tient le poste ensuite.
    </p>
    <ul v-else class="instance-master__list">
      <li v-for="s in sessions" :key="s.id" data-test="master-subject">
        <NuxtLink :to="sessionPath(s)" class="instance-sessions__link" @click="$emit('close')">
          <b>{{ s.title || s.name }}</b>
          <span class="instance-sessions__meta"><span class="mono">{{ s.name }}</span> · {{ ago(s.ended_at ?? s.started_at, now) }}<template v-if="s.pending"> · +{{ s.pending }} en attente</template></span>
        </NuxtLink>
        <SessionStatus :status="s.status" :pending="s.pending" />
      </li>
    </ul>
    <BaseComposer v-model="draft" :busy="busy" :failure="failure" :rows="2" icon="i-lucide-message-square-plus" label="Nouveau sujet"
                  placeholder="Le sujet (facultatif)…" aria-label="Sujet d'un nouveau sujet de l'instance" optional data-test="master-new" @submit="$emit('start')" />
    <NuxtLink to="/instance" class="instance-pop__link" data-test="master-link" @click="$emit('close')">La page Instance <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
  </div>
</template>
