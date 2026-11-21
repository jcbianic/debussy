<script setup lang="ts">
// What waits for the Director, the most pressing first (computed by the domain): a tinted line per thing, with its act. The acts that
// restart everything (restart, update) are confirmed by a second click. Nothing to do: it says so. Their sentences are the console's (utils/attention.ts), worded from the kind.
import type { Attention, AttentionAct } from "../../utils/instance";

// An avatar changed in its library is the one line that carries its own choice (replace or keep, emitted as `choose`), under the images.
// `choice` is the last one made (its avatar, whether it goes, why it failed); `stamp` moves with each, to read the images again.
defineProps<{ items: readonly Attention[]; busy: AttentionAct | ""; choice?: { name: string; busy: boolean; failure: string }; stamp?: number }>();
const { t } = useI18n();
const tongue = useTongue();
const emit = defineEmits<{ act: [act: AttentionAct]; choose: [name: string, choice: "replace" | "keep"] }>();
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
      <li v-for="a in items" :key="`${a.kind}:${a.name}`" class="instance-attention__row" :data-tone="a.tone" :data-test="a.kind === 'template_changed' ? `attention-${a.kind}-${a.name}` : `attention-${a.kind}`">
        <div class="instance-attention__text"><b>{{ attentionWords(a, tongue).title }}</b><span v-if="attentionWords(a, tongue).detail">{{ attentionWords(a, tongue).detail }}</span></div>
        <InstanceAvatarChange v-if="a.kind === 'template_changed' && a.template === 'avatar'" :name="a.name" :stamp="stamp ?? 0" :busy="choice?.name === a.name && choice.busy"
                              :failure="choice?.name === a.name ? choice.failure : ''" @replace="emit('choose', a.name, 'replace')" @keep="emit('choose', a.name, 'keep')" />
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
