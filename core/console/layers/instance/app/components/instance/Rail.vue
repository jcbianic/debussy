<script setup lang="ts">
// The Instance page's rail: what one looks up without reading it each time. The instance's repository (its id, its folder), the engine
// (Debussy's version, where it runs from, what it follows), its state (its Data, the pause).
import type { About, UpdateCheck, Upkeep } from "../../utils/instance";

defineProps<{ about: About; upkeep: Upkeep | null; update: UpdateCheck | null; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
</script>

<template>
  <BaseFold v-if="about.instance" name="instance-rail-repo" :title="t('instance.rail.repo')" icon="i-lucide-folder-git-2">
    <dl class="facts" data-test="rail-repo">
      <dt>{{ t("instance.rail.id") }}</dt><dd class="mono">{{ about.instance.id }}</dd>
      <dt>{{ t("instance.rail.folder") }}</dt><dd><InstancePath :path="about.instance.folder" /></dd>
    </dl>
  </BaseFold>
  <BaseFold name="instance-rail-engine" :title="t('instance.rail.engine')" icon="i-lucide-cpu">
    <dl class="facts" data-test="rail-engine">
      <dt>{{ ENGINE_NAME }}</dt><dd class="mono">{{ debussyVersion(about, update) }}</dd>
      <dt>{{ t("instance.rail.runs") }}</dt><dd>{{ instanceEngine(about, tongue) }}</dd>
      <template v-if="about.checkout"><dt>{{ t("instance.rail.checkout") }}</dt><dd><InstancePath :path="about.checkout" /></dd></template>
      <template v-if="update"><dt>{{ t("instance.rail.follows") }}</dt><dd><InstancePath :path="update.source" /></dd><dt>{{ t("instance.rail.channel") }}</dt><dd>{{ update.channel }}</dd><dt>{{ t("instance.rail.checked") }}</dt><dd>{{ ago(update.checked_at, now) }}</dd></template>
    </dl>
  </BaseFold>
  <BaseFold name="instance-rail-state" :title="t('instance.rail.state')" icon="i-lucide-database">
    <dl class="facts" data-test="rail-state">
      <template v-if="about.runtime"><dt>{{ t("instance.rail.folder") }}</dt><dd><InstancePath :path="about.runtime" /></dd></template>
      <dt>{{ t("instance.rail.pause") }}</dt><dd>{{ upkeep?.paused ? t("instance.rail.pauseYes") : t("instance.rail.pauseNo") }}</dd>
    </dl>
  </BaseFold>
</template>
