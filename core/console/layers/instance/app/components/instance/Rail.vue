<script setup lang="ts">
import type { About, InstanceRepository, UpdateCheck, Upkeep } from "../../utils/instance";

/** `update` and `repository`: null when the gateway does not say them; while they are read, their facts keep their place, without their words. `upkeep`: null while it is not read. */
const props = defineProps<{ about: About; upkeep: Upkeep | null; update?: UpdateCheck | null; repository?: InstanceRepository | null; clock: () => number }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
// The ages it says, from the page's clock in computeds: a tick redraws the rail only when one changes.
const checked = computed(() => (props.update ? ago(props.update.checked_at, props.clock()) : "…"));
const fetched = computed(() => (props.repository?.fetched_at ? ago(props.repository.fetched_at, props.clock()) : t("instance.repository.never")));
</script>

<template>
  <BaseFold v-if="about.instance" name="instance-rail-repo" :title="t('instance.rail.repo')" icon="i-lucide-folder-git-2"
            :count="repository?.behind ? t('instance.repository.badge', { n: repository.behind }) : undefined" tone="warn" :count-label="repository ? repositoryAria(repository, tongue) : undefined">
    <dl class="facts" data-test="rail-repo">
      <dt>{{ t("instance.rail.id") }}</dt><dd class="mono">{{ about.instance.id }}</dd>
      <dt>{{ t("instance.rail.folder") }}</dt><dd><InstancePath :path="about.instance.folder" /></dd>
      <template v-if="repository?.state === 'none'"><dt>{{ t("instance.repository.commit") }}</dt><dd>{{ t("instance.repository.none") }}</dd></template>
      <template v-else-if="repository">
        <dt>{{ t("instance.repository.commit") }}</dt><dd class="mono">{{ repository.commit }}<template v-if="repository.state === 'detached'"> · {{ t("instance.repository.detached") }}</template><template v-else> · {{ repository.branch }}</template></dd>
        <dt v-if="repository.state !== 'detached'">{{ t("instance.repository.follows") }}</dt>
        <dd v-if="repository.state === 'untracked'">{{ t("instance.repository.untracked") }}</dd>
        <dd v-else-if="repository.state === 'gone'">{{ t("instance.repository.gone") }}</dd>
        <dd v-else-if="repository.state === 'tracked'" class="mono">{{ repository.upstream }}</dd>
        <template v-if="repository.state === 'tracked'"><dt>{{ t("instance.repository.position") }}</dt><dd :data-tone="repositoryTone(repository) ?? undefined">{{ repositoryPosition(repository, tongue) }}</dd></template>
        <template v-if="repository.modified"><dt>{{ t("instance.repository.modifiedLabel") }}</dt><dd>{{ t("instance.repository.files", { n: repository.modified }) }}</dd></template>
        <dt>{{ t("instance.repository.checkedLabel") }}</dt><dd>{{ fetched }}</dd>
      </template>
      <template v-for="fact in [t('instance.repository.commit'), t('instance.repository.follows'), t('instance.repository.position'), t('instance.repository.checkedLabel')]" v-else-if="repository === undefined" :key="fact"><dt>{{ fact }}</dt><dd>…</dd></template>
    </dl>
  </BaseFold>
  <BaseFold name="instance-rail-engine" :title="t('instance.rail.engine')" icon="i-lucide-cpu">
    <dl class="facts" data-test="rail-engine">
      <dt>{{ ENGINE_NAME }}</dt><dd class="mono">{{ debussyVersion(about, update) }}</dd>
      <dt>{{ t("instance.rail.runs") }}</dt><dd>{{ instanceEngine(about, tongue) }}</dd>
      <template v-if="about.checkout"><dt>{{ t("instance.rail.checkout") }}</dt><dd><InstancePath :path="about.checkout" /></dd></template>
      <template v-if="update !== null">
        <dt>{{ t("instance.rail.follows") }}</dt><dd><InstancePath v-if="update" :path="update.source" /><template v-else>…</template></dd>
        <dt>{{ t("instance.rail.channel") }}</dt><dd>{{ update?.channel ?? "…" }}</dd>
        <dt>{{ t("instance.rail.checked") }}</dt><dd>{{ checked }}</dd>
      </template>
    </dl>
  </BaseFold>
  <BaseFold name="instance-rail-state" :title="t('instance.rail.state')" icon="i-lucide-database">
    <dl class="facts" data-test="rail-state">
      <template v-if="about.runtime"><dt>{{ t("instance.rail.folder") }}</dt><dd><InstancePath :path="about.runtime" /></dd></template>
      <dt>{{ t("instance.rail.pause") }}</dt><dd>{{ !upkeep ? "…" : upkeep.paused ? t("instance.rail.pauseYes") : t("instance.rail.pauseNo") }}</dd>
    </dl>
  </BaseFold>
</template>
