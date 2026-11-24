<script setup lang="ts">
// The instance's catalogue of avatars (ADR 0088): each image a source offers or the instance has pulled, the instance's when pulled and the
// source's while offered, with its state, its source and a mark when its source holds another image (the choice, replace or keep, is in the
// tab Updates). One a source offers is pulled from here. Presenter: the page acts (useLibrary).
import type { AvatarView } from "../../utils/library";

const props = defineProps<{ avatars: AvatarView[]; busy?: boolean }>();
defineEmits<{ pull: [name: string]; "pull-collection": [collection: string] }>();
const { t } = useI18n();

// A collection is a sub-folder of the source's avatars/ (ADR 0088 D1): its avatars together, the named ones in the order they come, those of
// none last. `lacking` is what pulling the collection would add: the ones the instance does not have yet.
const groups = computed(() => {
  const by = new Map<string, AvatarView[]>();
  for (const a of props.avatars) by.set(a.collection ?? "", [...(by.get(a.collection ?? "") ?? []), a]);
  const named = [...by].filter(([c]) => c);
  const loose = by.get("");
  return [...named, ...(loose ? [["", loose] as const] : [])].map(([collection, members]) => ({
    collection, members, lacking: members.filter((a) => a.state === "offered").length,
  }));
});
</script>

<template>
  <section class="skills-section" data-test="library-avatars">
    <div v-for="g in groups" :key="g.collection" class="library-collection" data-test="library-collection">
      <header class="library-collection__head">
        <h3 class="library-collection__title" data-test="library-collection-title">{{ g.collection || t("agent.libraryAvatars.loose") }}</h3>
        <template v-if="g.collection">
          <span v-if="!g.lacking" class="skills-row__meta" data-test="library-collection-why">{{ t("agent.libraryAvatars.allPulled") }}</span>
          <UButton size="xs" icon="i-lucide-download" :label="t('agent.libraryAvatars.pullCollection', { n: g.lacking })" :disabled="busy || !g.lacking" data-test="library-collection-pull" @click="$emit('pull-collection', g.collection)" />
        </template>
      </header>
    <ul class="library-avatars" role="list">
      <li v-for="a in g.members" :key="a.name" class="library-avatar" data-test="library-avatar">
        <img :src="avatarImage(a)" :alt="a.name" class="library-avatar__image" loading="lazy">
        <b class="mono">{{ a.name }}</b>
        <span class="skills-row__meta">
          <BasePill :tone="a.state === 'pulled' ? 'ok' : 'neutral'">{{ a.state === "pulled" ? t("agent.libraryAvatars.pulled") : t("agent.libraryAvatars.offered") }}</BasePill>
          <BasePill v-if="a.update" tone="warn" outline data-test="library-avatar-update">{{ t("agent.libraryAvatars.moved") }}</BasePill>
          <span class="library-avatar__source" :title="a.source">{{ a.source }}</span>
        </span>
        <UButton v-if="a.state === 'offered'" size="xs" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :disabled="busy" data-test="library-avatar-pull" @click="$emit('pull', a.name)" />
      </li>
    </ul>
    </div>
    <BaseEmpty v-if="!groups.length">{{ t("agent.libraryAvatars.none") }}</BaseEmpty>
  </section>
</template>
