<script setup lang="ts">
// What waits for the Director, the most pressing first (computed by the domain): a tinted line per thing, with its act. The acts that
// restart everything (restart, update) are confirmed by a second click. Nothing to do: it says so. Their sentences are the console's (utils/attention.ts), worded from the kind.
import type { Attention, AttentionAct } from "../../utils/instance";

const props = defineProps<{ items: readonly Attention[]; busy: AttentionAct | ""; clock: () => number }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
/** Each item's words, from the page's clock: a tick redraws only an item whose words it changed. */
const words = computed<ReturnType<typeof attentionWords>[]>((before) => keepSame(before, props.items.map((a) => attentionWords(a, tongue.value, zone.value, props.clock()))));
const emit = defineEmits<{ act: [act: AttentionAct]; copy: [text: string] }>();
const confirming = ref<string | null>(null);
function press(a: Attention) {
  const act = a.act ?? "";
  if (instanceActButton(act, tongue.value)?.confirm && confirming.value !== a.kind) { confirming.value = a.kind; return; }
  confirming.value = null;
  emit("act", act);
}
</script>

<template>
  <section class="instance-attention" data-test="attention">
    <header class="instance-attention__head">
      <h2>{{ t("instance.attention.title") }}</h2>
      <BasePill v-if="items.length" tone="warn">{{ items.length }}</BasePill>
    </header>
    <p v-if="!items.length" class="instance-attention__none" data-test="attention-none">{{ t("instance.attention.none") }}</p>
    <ul v-else>
      <li v-for="(a, i) in items" :key="a.kind" class="instance-attention__row" :data-tone="a.tone" :data-test="`attention-${a.kind}`">
        <div class="instance-attention__text"><b>{{ words[i]!.title }}</b><span v-if="words[i]!.detail">{{ words[i]!.detail }}</span></div>
        <ul v-if="attentionAgents(a).length" class="instance-attention__agents">
          <li v-for="x in attentionAgents(a)" :key="x.id"><NuxtLink :to="`/agents/${encodeURIComponent(x.id)}`" data-test="attention-agent">{{ x.name }}</NuxtLink><BaseRole :title="x.title" :description="x.description" /></li>
        </ul>
        <div v-for="l in attentionCommands(a)" :key="l.id" class="instance-attention__login">
          <code class="mono" data-test="attention-command">{{ l.command }}</code>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-copy" :aria-label="l.server ? t('instance.attention.copy', { server: l.server }) : t('instance.repository.copy')"
                   data-test="attention-copy" @click="emit('copy', l.command)" />
        </div>
        <div v-if="instanceActButton(a.act ?? '', tongue)" class="instance-attention__acts">
          <UButton size="sm" :color="a.act === 'update' ? 'primary' : 'neutral'" :variant="a.act === 'update' || confirming === a.kind ? 'solid' : 'outline'"
                   :icon="instanceActButton(a.act ?? '', tongue)!.icon" :loading="busy === a.act"
                   :label="confirming === a.kind ? instanceActButton(a.act ?? '', tongue)!.confirm : instanceActButton(a.act ?? '', tongue)!.label"
                   :data-test="`attention-act-${a.act}`" @click="press(a)" />
          <UButton v-if="confirming === a.kind" size="sm" color="neutral" variant="ghost" :label="t('instance.cancel')" data-test="attention-cancel" @click="confirming = null" />
        </div>
      </li>
    </ul>
  </section>
</template>
