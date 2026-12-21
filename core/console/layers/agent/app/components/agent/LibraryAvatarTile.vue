<script setup lang="ts">
// the « Tirer » button or « tiré » mark comes last, so that tiles side by side align
import type { AvatarView } from "../../utils/library";

defineProps<{ avatar: AvatarView; busy?: boolean }>();
defineEmits<{ pull: [name: string] }>();
const { t } = useI18n();
</script>

<template>
  <li class="library-avatar" data-test="library-avatar">
    <img :src="avatarImage(avatar)" :alt="avatarLabel(avatar.name)" class="library-avatar__image" loading="lazy">
    <span class="library-avatar__name" :title="avatar.name + ' · ' + (avatar.source || t('agent.libraryAvatars.own'))" data-test="library-avatar-name">{{ avatarLabel(avatar.name) }}</span>
    <UIcon v-if="avatar.update" name="i-lucide-refresh-cw" class="library-avatar__moved icon-s" :title="t('agent.libraryAvatars.moved')" data-test="library-avatar-update" />
    <UButton v-if="avatar.state === 'offered'" size="xs" icon="i-lucide-download" :label="t('agent.libraryAvatars.pull')" :aria-label="t('agent.libraryAvatars.pullOne', { name: avatarLabel(avatar.name) })" :disabled="busy" data-test="library-avatar-pull" @click="$emit('pull', avatar.name)" />
    <span v-else class="library-avatar__pulled" data-test="library-avatar-state"><UIcon name="i-lucide-check" class="icon-s" aria-hidden="true" />{{ t("agent.libraryAvatars.pulled") }}</span>
  </li>
</template>
