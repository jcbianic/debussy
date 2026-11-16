<script setup lang="ts">
// The Instance page's rail: what one looks up without reading it each time. The instance's repository (its id, its folder), the engine
// (Debussy's version, where it runs from, what it follows), its state (its Data, the pause).
import type { About, UpdateCheck, Upkeep } from "../../utils/instance";

defineProps<{ about: About; upkeep: Upkeep | null; update: UpdateCheck | null; now: number }>();
</script>

<template>
  <BaseFold v-if="about.instance" title="Dépôt de l'instance" icon="i-lucide-folder-git-2">
    <dl class="facts" data-test="rail-repo">
      <dt>Id</dt><dd class="mono">{{ about.instance.id }}</dd>
      <dt>Dossier</dt><dd><InstancePath :path="about.instance.folder" /></dd>
    </dl>
  </BaseFold>
  <BaseFold title="Moteur" icon="i-lucide-cpu">
    <dl class="facts" data-test="rail-engine">
      <dt>Debussy</dt><dd class="mono">{{ debussyVersion(about, update) }}</dd>
      <dt>Tourne</dt><dd>{{ instanceEngine(about) }}</dd>
      <template v-if="about.checkout"><dt>Checkout</dt><dd><InstancePath :path="about.checkout" /></dd></template>
      <template v-if="update"><dt>Suit</dt><dd><InstancePath :path="update.source" /></dd><dt>Canal</dt><dd>{{ update.channel }}</dd><dt>Vérifié</dt><dd>{{ ago(update.checked_at, now) }}</dd></template>
    </dl>
  </BaseFold>
  <BaseFold title="État" icon="i-lucide-database">
    <dl class="facts" data-test="rail-state">
      <template v-if="about.runtime"><dt>Dossier</dt><dd><InstancePath :path="about.runtime" /></dd></template>
      <dt>Pause</dt><dd>{{ upkeep?.paused ? "oui : rien de nouveau ne démarre" : "non" }}</dd>
    </dl>
  </BaseFold>
</template>
