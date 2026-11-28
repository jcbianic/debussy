<script setup lang="ts">
// One avatar of the catalogue as a tile: its image, its state, its source and a mark when its source holds another image. Presenter.
import type { AvatarView } from "../../utils/library";

defineProps<{ avatar: AvatarView; busy?: boolean }>();
defineEmits<{ pull: [name: string]; source: [source: string] }>();
const { t } = useI18n();
</script>

<template>
  <li class="library-avatar" data-test="library-avatar">
    <img :src="avatarImage(avatar)" :alt="avatar.name" class="library-avatar__image" loading="lazy">
    <b class="mono">{{ avatar.name }}</b>
    <span class="skills-row__meta">
      <BasePill :tone="avatar.state === 'pulled' ? 'ok' : 'neutral'">{{ avatar.state === "pulled" ? t("agent.libraryAvatars.pulled") : t("agent.libraryAvatars.offered") }}</BasePill>
      <BasePill v-if="avatar.update" tone="warn" outline data-test="library-avatar-update">{{ t("agent.libraryAvatars.moved") }}</BasePill>
      <BaseLibraryBy v-if="avatar.source" class="library-avatar__source" :source="avatar.source" @source="$emit('source', $event)" />
    </span>
    <UButton v-if="avatar.state === 'offered'" size="xs" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :disabled="busy" data-test="library-avatar-pull" @click="$emit('pull', avatar.name)" />
  </li>
</template>
