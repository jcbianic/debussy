<script setup lang="ts">
// A link deposited on a card (a pull request, a ticket): its title, where it points, by whom and when, what GitHub says of it once the
// page has read it (open, merged, closed; nothing for a link it cannot say anything of), and a way to open it in another tab. It draws;
// the page reads.
import type { CardArtifact, CardLinkState } from "../../utils/cards";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = defineProps<{ link: CardArtifact; read?: CardLinkState }>();
// A link deposited with no title is named by its address: GitHub's title, when it gave one, says more.
const title = computed(() => (props.link.name === props.link.url && props.read?.title) || props.link.name);
// The icon is a pull request's only when the domain says it is one (`pull`, read with the state); any other link has the link's.
const icon = computed(() => (props.read?.pull ? "i-lucide-git-pull-request" : "i-lucide-link"));
const state = computed(() => cardLinkState(props.read?.state ?? "", tongue.value));
</script>

<template>
  <div class="card-linkrow" :data-test="`card-link-${link.id}`">
    <UIcon :name="icon" class="card-linkrow__icon" />
    <div class="card-linkrow__main">
      <b class="card-linkrow__title">{{ title }}</b>
      <small>{{ cardLinkWhere(link.url) }} · {{ link.actor_name }} · {{ shortTime(link.at) }}</small>
    </div>
    <BasePill v-if="state" :tone="state.tone" outline data-test="card-link-state">{{ state.label }}</BasePill>
    <a :href="link.url" target="_blank" rel="noopener noreferrer" class="card-open" data-test="card-link-open">{{ t("card.link.open") }} <UIcon name="i-lucide-external-link" /></a>
  </div>
</template>
