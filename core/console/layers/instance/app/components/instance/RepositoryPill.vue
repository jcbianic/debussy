<script setup lang="ts">
// The header's pill for the instance's folder, on every page, only when there is a gap (`gap`, the domain's rule): ↓3 commits to pull (warn),
// ↑1 not pushed (neutral), both (warn). Its popover: the commits to pull, what is here and not pushed, the files modified, when it was checked, the check
// now, the command that pulls (shown, with its copy: the module Git composed it, nothing here does) and the way to the Instance page. A last check
// that failed fades the pill (`data-stale`) and says why in the popover, nothing red: the figures are those of the last that worked.
import type { InstanceRepository } from "../../utils/instance";

const props = defineProps<{ repository: InstanceRepository | null; clock: () => number; checking: boolean; failure: string }>();
const emit = defineEmits<{ check: []; copy: [command: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
const open = ref(false);
const tone = computed(() => (props.repository ? repositoryTone(props.repository) : null));
const stale = computed(() => !!props.repository?.failed);
const name = computed(() => props.repository!.folder.split("/").filter(Boolean).pop() ?? "");
</script>

<template>
  <UPopover v-if="repository && tone" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="instance-pill" :data-tone="tone" :data-stale="stale || undefined" :aria-label="repositoryAria(repository, tongue)" data-test="repository-pill">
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
        <template v-if="repository.incoming.length">
          <p class="instance-pop__hint">{{ t("instance.repository.incoming") }}</p>
          <ul class="instance-incoming" data-test="repository-incoming">
            <li v-for="c in repository.incoming" :key="c.commit"><code class="mono">{{ c.commit }}</code><span class="instance-incoming__subject" :title="c.subject">{{ c.subject }}</span><span class="instance-pop__hint">{{ ago(c.when, clock()) }}</span></li>
          </ul>
        </template>
        <p v-if="repository.ahead" class="instance-pop__text" data-test="repository-here">{{ t("instance.repository.aheadHere", { n: repository.ahead }) }}</p>
        <p v-if="repository.modified" class="instance-pop__text" data-test="repository-modified">{{ t("instance.repository.modified", { n: repository.modified }) }}</p>
        <p class="instance-pop__hint" data-test="repository-checked">{{ repository.fetched_at ? t("instance.repository.checked", { ago: ago(repository.fetched_at, clock()) }) : t("instance.repository.never") }}</p>
        <BaseNotice v-if="repository.failed" tone="info" icon="i-lucide-cloud-off" data-test="repository-failed">{{ t("instance.repository.failed", { ago: ago(repository.checked_at, clock()) }) }}</BaseNotice>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
        <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :loading="checking" :label="checking ? t('instance.repository.checking') : t('instance.repository.check')" data-test="repository-check" @click="emit('check')" />
        <div v-if="repository.command" class="instance-attention__login">
          <code class="mono" data-test="repository-command">{{ repository.command }}</code>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-copy" :aria-label="t('instance.repository.copy')" data-test="repository-copy" @click="emit('copy', repository.command)" />
        </div>
        <p v-if="repository.gap === 'both'" class="instance-pop__hint" data-test="repository-rebase">{{ t("instance.repository.rebase") }}</p>
        <NuxtLink to="/instance" class="instance-pop__link" data-test="repository-link" @click="open = false">{{ t("instance.page") }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
