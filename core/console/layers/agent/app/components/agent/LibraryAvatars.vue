<script setup lang="ts">
// The instance's catalogue of avatars (ADR 0088): each image a source offers or the instance has pulled, the instance's when pulled and the
// source's while offered, with its state, its source and a mark when its source holds another image (the choice, replace or keep, is in the
// tab Updates). One a source offers is pulled from here. Presenter: the page acts (useLibrary).
import type { AvatarView } from "../../utils/library";

defineProps<{ avatars: AvatarView[]; busy?: boolean }>();
defineEmits<{ pull: [name: string] }>();
const { t } = useI18n();
</script>

<template>
  <section class="skills-section" data-test="library-avatars">
    <ul v-if="avatars.length" class="library-avatars" role="list">
      <li v-for="a in avatars" :key="a.name" class="library-avatar" data-test="library-avatar">
        <img :src="avatarImage(a)" :alt="a.name" class="library-avatar__image" loading="lazy">
        <b class="mono">{{ a.name }}</b>
        <span class="skills-row__meta">
          <BasePill :tone="a.state === 'pulled' ? 'ok' : 'neutral'">{{ a.state === "pulled" ? t("agent.libraryAvatars.pulled") : t("agent.libraryAvatars.offered") }}</BasePill>
          <BasePill v-if="a.update" tone="warn" outline data-test="library-avatar-update">{{ t("agent.libraryAvatars.moved") }}</BasePill>
          <span>{{ a.source }}</span>
        </span>
        <UButton v-if="a.state === 'offered'" size="xs" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :disabled="busy" data-test="library-avatar-pull" @click="$emit('pull', a.name)" />
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("agent.libraryAvatars.none") }}</BaseEmpty>
  </section>
</template>
