<script setup lang="ts">
// La session de l'instance : une session de Claude Code dans le dossier de l'instance, qui la met en place avec le Directeur et la
// tient à jour. Sans elle, de quoi la démarrer ; avec elle, son nom (qui mène à sa conversation), son statut, et de quoi lui écrire.
import { instanceSessionPath, type InstanceSession } from "../../utils/instance";

defineProps<{ session: InstanceSession | null; busy: boolean; failure: string }>();
const draft = defineModel<string>({ required: true });
defineEmits<{ tell: [] }>();
</script>

<template>
  <section class="instance-section" data-test="instance-session">
    <h2>Session de l'instance</h2>
    <template v-if="!session">
      <p class="instance-hint">
        Une session de Claude Code, dans le dossier de l'instance, qui la met en place avec vous : sa définition (<code>debussy.toml</code>),
        son README et son CLAUDE.md, l'accès au Product. Elle la redémarre quand sa définition a changé.
      </p>
      <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
      <div>
        <UButton icon="i-lucide-play" label="Démarrer la session de l'instance" :loading="busy" data-test="instance-session-start" @click="$emit('tell')" />
      </div>
    </template>
    <template v-else>
      <BaseMeta data-test="instance-session-meta">
        <NuxtLink :to="instanceSessionPath(session.name)" class="instance-link">{{ session.name }}</NuxtLink>
        <BasePill>{{ session.status }}</BasePill>
        <span v-if="session.pending">+{{ session.pending }} en attente</span>
      </BaseMeta>
      <BaseComposer v-model="draft" :busy="busy" :failure="failure" placeholder="Ce que la session de l'instance doit faire…"
                    aria-label="Message à la session de l'instance" data-test="instance-session-composer" @submit="$emit('tell')" />
    </template>
  </section>
</template>
