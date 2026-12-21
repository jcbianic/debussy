<script setup lang="ts">
// The header's pill, on every page: which Debussy runs (its version, and from a checkout its commit), its dot tinted by what the last
// check says, and how many versions are above it when it lags. Its popover: that check and when it was made, the acts
// (InstanceUpdateActs: check now, update) and the way to the Instance page, which follows an update. Nothing before the instance is read.
import type { About, UpdateCheck, Upkeep } from "../../utils/instance";

const props = defineProps<{
  about: About | null; update: UpdateCheck | null; upkeep: Pick<Upkeep, "ledger" | "reads" | "attention"> | null; clock: () => number;
  checking: boolean; checkError: string; applying: boolean; applyError: string;
}>();
const emit = defineEmits<{ check: []; apply: [version?: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago, zone } = useFormat();
const open = ref(false);
const toast = useToast();
async function copy(command: string) {
  const done = await copyText(command);
  toast.add(done ? { title: t("instance.repository.copied"), description: command } : { title: t("instance.repository.copyFailed"), description: command, color: "error" });
}
const verdict = computed(() => (props.update ? updateVerdict(props.update, tongue.value) : null));
const lag = computed(() => updatePill(props.update, tongue.value));
const mismatch = computed(() => ledgerMismatch(props.upkeep));
const alert = computed(() => instanceAlert(props.upkeep));
const tone = computed(() => instancePillTone(verdict.value?.tone, alert.value));
const label = computed(() => {
  const version = debussyVersion(props.about!, props.update);
  const gap = !mismatch.value || !props.upkeep ? "" : ` · ${props.upkeep.ledger > props.upkeep.reads ? t("instance.update.ledgerAhead") : t("instance.update.ledgerBehind")}`;
  return `${lag.value ? t("instance.update.ariaLag", { version, lag: lag.value }) : t("instance.update.aria", { version })}${gap}`;
});
const versions = computed(() => instanceVersions(props.about, props.update));
function apply(...version: [string?]) { open.value = false; emit("apply", ...version); }
watch(() => props.applyError, (e) => { if (e) open.value = true; });   // a refusal is said where the click was: the window closed at the click, so it opens again on it
</script>

<template>
  <UPopover v-if="about" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="instance-pill" :data-tone="tone" :aria-label="label"
            data-test="update-pill">
      <UIcon :name="about.commit ? 'i-lucide-git-commit-horizontal' : 'i-lucide-tag'" class="icon-s" />
      <span class="instance-pill__dot" aria-hidden="true" />
      <span class="instance-pill__version">{{ debussyVersion(about, update) }}</span>
      <span v-if="update?.behind.length" class="instance-pill__lag" data-test="update-lag"><UIcon name="i-lucide-arrow-up" class="icon-s" />{{ update.behind.length }}</span>
    </button>
    <template #content>
      <div class="instance-pop" data-test="update-pop">
        <p class="instance-pop__head">
          <b>{{ ENGINE_NAME }} <span class="mono">{{ debussyVersion(about, update) }}</span></b>
          <BasePill v-if="verdict" :tone="verdict.tone" outline>{{ update?.behind.length ? t("instance.debussy.late") : t("instance.debussy.current") }}</BasePill>
        </p>
        <ol v-if="update" class="instance-track" :aria-label="t('instance.versions')">
          <li v-for="s in instanceVersionTrack(update)" :key="s.label" :data-at="s.at"><span class="instance-track__dot" />{{ s.label }}</li>
        </ol>
        <p class="instance-pop__text" data-test="update-verdict">{{ verdict?.text ?? t("instance.update.unchecked") }}</p>
        <p v-if="update" class="instance-pop__hint" :title="update.source">{{ t("instance.update.checked", { ago: ago(update.checked_at, clock()) }) }}</p>
        <p v-if="upkeep" class="instance-pop__hint" data-test="update-ledger">{{ t("instance.update.ledger", { ledger: upkeep.ledger, reads: upkeep.reads }) }}</p>
        <BaseNotice v-if="mismatch" tone="bad" icon="i-lucide-database-zap" data-test="update-ledger-alert">{{ attentionWords(mismatch, tongue, zone, clock()).title }} {{ attentionWords(mismatch, tongue, zone, clock()).detail }}</BaseNotice>
        <BaseNotice v-if="alert?.kind === 'no_taker'" tone="bad" icon="i-lucide-circle-alert" data-test="update-taker-alert" class="instance-pop__notice">
          <span class="instance-pop__notice-text">{{ attentionWords(alert, tongue, zone, clock()).title }} {{ attentionWords(alert, tongue, zone, clock()).detail }}</span>
          <span class="instance-attention__login" data-test="update-taker-command">
            <code class="mono">{{ alert.command }}</code>
            <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-copy" :aria-label="t('instance.repository.copy')" @click="copy(alert.command)" />
          </span>
        </BaseNotice>
        <BaseNotice v-if="checkError" tone="bad" icon="i-lucide-unplug">{{ checkError }}</BaseNotice>
        <BaseNotice v-if="applyError" tone="bad" icon="i-lucide-circle-alert">{{ applyError }}</BaseNotice>
        <InstanceUpdateActs :checking="checking" :updatable="about.updatable" :applying="applying" :updating="false" :versions="versions" @check="$emit('check')" @apply="apply" />
        <NuxtLink to="/instance" class="instance-pop__link" data-test="update-pop-link" @click="open = false">{{ t("instance.page") }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
