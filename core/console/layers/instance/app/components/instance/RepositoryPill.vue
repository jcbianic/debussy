<script setup lang="ts">
// a last check that failed fades the pill (`data-stale`) and says why in the popover, nothing red
import type { InstanceAligned, InstanceRepository } from "../../utils/instance";

const props = defineProps<{ repository?: InstanceRepository | null; clock: () => number; checking: boolean; failure: string; pulling: boolean; pulled: InstanceAligned | null; refusal: string }>();
const emit = defineEmits<{ check: []; copy: [command: string]; pull: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
const open = defineModel<boolean>("open", { default: false });
const gap = computed(() => (props.repository ? repositoryTone(props.repository) : null));
const tone = computed(() => gap.value ?? "ok");
// what a pull did takes the place of the list and the button, until a new delay shows
const result = computed(() => (props.repository?.behind ? null : props.pulled));
const stale = computed(() => !!props.repository?.failed);
const name = computed(() => props.repository!.folder.split("/").filter(Boolean).pop() ?? "");
</script>

<template>
  <UPopover v-if="repository && (gap || open)" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="instance-pill" :data-tone="tone" :data-stale="stale || undefined" :aria-label="repositoryAria(repository, tongue)" :title="repositoryAria(repository, tongue)" data-test="repository-pill">
      <UIcon name="i-lucide-folder-git-2" class="icon-s" />
      <span class="instance-pill__dot" aria-hidden="true" />
      <span v-if="repository.behind" class="instance-pill__gap" data-test="repository-behind"><UIcon name="i-lucide-arrow-down" class="icon-s" />{{ repository.behind }}</span>
      <span v-if="repository.ahead" class="instance-pill__gap" data-test="repository-ahead"><UIcon name="i-lucide-arrow-up" class="icon-s" />{{ repository.ahead }}</span>
    </button>
    <template #content>
      <div class="instance-pop" data-test="repository-pop">
        <p class="instance-pop__head">
          <b>{{ t("instance.repository.title", { name }) }}</b>
          <BasePill :tone="tone" outline>{{ repositoryPosition(repository, tongue) }}</BasePill>
        </p>
        <p class="instance-pop__hint mono">{{ t("instance.repository.runsOn", { commit: repository.commit, branch: repository.branch, upstream: repository.upstream }) }}</p>
        <template v-if="result">
          <div class="instance-pop__result" data-test="repository-result">
            <UIcon name="i-lucide-check" class="icon-s" />
            <span>{{ t("instance.repository.pulled", { n: result.changed.length }, result.changed.length) }}</span>
            <span class="instance-pop__hint">{{ result.following ? t("instance.repository.updating") : t("instance.repository.reloaded") }}</span>
          </div>
          <template v-if="result.invalid.length">
            <p class="draft-pop__label" data-tone="warn"><UIcon name="i-lucide-file-warning" class="icon-s" />{{ t("instance.draft.invalid") }} <span class="num">{{ result.invalid.length }}</span></p>
            <ul class="draft-pop__list draft-pop__list--wrap" data-tone="warn" data-test="repository-invalid"><li v-for="f in result.invalid" :key="f"><UIcon name="i-lucide-file-warning" class="icon-s" /><span>{{ f }}</span></li></ul>
          </template>
          <p v-if="result.reloaded?.restart.length" class="instance-pop__text" data-test="repository-restart">{{ t("instance.repository.restartNeeded") }}</p>
        </template>
        <template v-else-if="repository.incoming.length">
          <p class="instance-pop__hint">{{ t("instance.repository.incoming") }}</p>
          <ul class="instance-incoming" data-test="repository-incoming">
            <li v-for="c in repository.incoming" :key="c.commit"><code class="mono">{{ c.commit }}</code><span class="instance-incoming__subject" :title="c.subject">{{ c.subject }}</span><span class="instance-pop__hint">{{ ago(c.when, clock()) }}</span></li>
          </ul>
        </template>
        <p v-if="repository.ahead" class="instance-pop__text" data-test="repository-here">{{ t("instance.repository.aheadHere", { n: repository.ahead }) }}</p>
        <p v-if="repository.modified" class="instance-pop__text" data-test="repository-modified">{{ t("instance.repository.modified", { n: repository.modified }) }}</p>
        <BaseNotice v-if="refusal" tone="bad" icon="i-lucide-circle-alert" class="instance-pop__refusal" data-test="repository-refusal">
          <span class="instance-pop__refusal-text">
            <b v-if="repository.behind" data-test="repository-unmoved">{{ t("instance.repository.unmoved") }}</b>
            <span class="instance-pop__refusal-why" data-test="repository-refusal-why">{{ refusal }}</span>
          </span>
        </BaseNotice>
        <div v-if="repository.gap === 'behind'" class="instance-pop__act">
          <UButton size="sm" block :color="refusal ? 'neutral' : undefined" :variant="refusal ? 'outline' : undefined" :icon="refusal ? 'i-lucide-rotate-cw' : 'i-lucide-arrow-down-to-line'" :loading="pulling"
                   :label="pulling ? t('instance.repository.pulling') : refusal ? t('instance.repository.retry') : t('instance.repository.pull', { n: repository.behind }, repository.behind)" data-test="repository-pull" @click="emit('pull')" />
          <p class="instance-pop__hint" data-test="repository-pull-hint">{{ t("instance.repository.pullHint") }}</p>
        </div>
        <div v-if="repository.command" class="instance-attention__login">
          <code class="mono" data-test="repository-command">{{ repository.command }}</code>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-copy" :aria-label="t('instance.repository.copy')" data-test="repository-copy" @click="emit('copy', repository.command)" />
        </div>
        <p v-if="repository.gap === 'both'" class="instance-pop__hint" data-test="repository-rebase">{{ t("instance.repository.rebase") }}</p>
        <p class="instance-pop__hint instance-pop__checked">
          <span data-test="repository-checked">{{ repository.fetched_at ? t("instance.repository.checked", { ago: ago(repository.fetched_at, clock()) }) : t("instance.repository.never") }}</span>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-refresh-cw" :loading="checking" :disabled="pulling"
                   :aria-label="checking ? t('instance.repository.checking') : t('instance.repository.check')" :title="checking ? t('instance.repository.checking') : t('instance.repository.check')"
                   data-test="repository-check" @click="emit('check')" />
        </p>
        <BaseNotice v-if="repository.failed" tone="info" icon="i-lucide-cloud-off" data-test="repository-failed">{{ t("instance.repository.failed", { ago: ago(repository.checked_at, clock()) }) }}</BaseNotice>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
        <NuxtLink to="/instance" class="instance-pop__link" data-test="repository-link" @click="open = false">{{ t("instance.page") }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
