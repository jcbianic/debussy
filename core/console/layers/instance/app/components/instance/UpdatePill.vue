<script setup lang="ts">
// The header's pill, on every page: which Debussy runs (its version, and from a checkout its commit), its dot tinted by what the last
// check says, and how many versions (or commits) are above it when it lags. Its popover: that check and when it was made, the acts
// (InstanceUpdateActs: check now, update) and the way to the Instance page, which follows an update. Nothing before the instance is read.
import type { About, UpdateCheck } from "../../utils/instance";

const props = defineProps<{
  about: About | null; update: UpdateCheck | null; now: number;
  checking: boolean; checkError: string; applying: boolean; applyError: string;
}>();
const emit = defineEmits<{ check: []; apply: [version?: string] }>();
const open = ref(false);
const verdict = computed(() => (props.update ? updateVerdict(props.update) : null));
const lag = computed(() => updatePill(props.update));
const versions = computed(() => instanceVersions(props.about, props.update));
function apply(...version: [string?]) { open.value = false; emit("apply", ...version); }
</script>

<template>
  <UPopover v-if="about" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="instance-pill" :data-tone="verdict?.tone ?? 'neutral'" :aria-label="`Debussy ${debussyVersion(about, update)}${lag ? ` : ${lag}` : ''}`"
            data-test="update-pill">
      <UIcon :name="about.commit ? 'i-lucide-git-commit-horizontal' : 'i-lucide-tag'" class="icon-s" />
      <span class="instance-pill__dot" aria-hidden="true" />
      <span class="instance-pill__version">{{ debussyVersion(about, update) }}</span>
      <span v-if="update?.behind.length" class="instance-pill__lag" data-test="update-lag"><UIcon name="i-lucide-arrow-up" class="icon-s" />{{ update.behind.length }}</span>
    </button>
    <template #content>
      <div class="instance-pop" data-test="update-pop">
        <p class="instance-pop__head">
          <b>Debussy <span class="mono">{{ debussyVersion(about, update) }}</span></b>
          <BasePill v-if="verdict" :tone="verdict.tone" outline>{{ update?.behind.length ? "en retard" : "à jour" }}</BasePill>
        </p>
        <ol v-if="update" class="instance-track" aria-label="Versions">
          <li v-for="s in instanceVersionTrack(update)" :key="s.label" :data-at="s.at"><span class="instance-track__dot" />{{ s.label }}</li>
        </ol>
        <p class="instance-pop__text" data-test="update-verdict">{{ verdict?.text ?? "Rien n'est vérifié : le dépôt de Debussy n'a pas répondu." }}</p>
        <p v-if="update" class="instance-pop__hint" :title="update.source">Vérifié {{ ago(update.checked_at, now) }}</p>
        <BaseNotice v-if="checkError" tone="bad" icon="i-lucide-unplug">{{ checkError }}</BaseNotice>
        <BaseNotice v-if="applyError" tone="bad" icon="i-lucide-circle-alert">{{ applyError }}</BaseNotice>
        <InstanceUpdateActs :checking="checking" :updatable="about.updatable" :applying="applying" :updating="false" :versions="versions" @check="$emit('check')" @apply="apply" />
        <NuxtLink to="/instance" class="instance-pop__link" data-test="update-pop-link" @click="open = false">La page Instance <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
