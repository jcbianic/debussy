<script setup lang="ts">
// The rail's settings of the line: the cap on the jobs running at once (a minus and a plus, within the bounds the gateway gives), the
// timeout a job gets when it asks for none (in minutes), the memory a job may weigh (in Gio), and the level of the machine from which the line holds; each says where it
// comes from, and one set here can be handed back to the environment's. Anyone reads, the Director sets (the console is theirs).
// Presenter: the page reads the ceilings and sends what it emits (useQueueCeilings).
import type { QueueCeilings, SetQueueCeilings } from "../../utils/queue";

const props = defineProps<{ ceilings: QueueCeilings | null; busy: boolean; failure: string }>();
const emit = defineEmits<{ set: [body: SetQueueCeilings]; reset: [names: string[]] }>();
const minutes = ref("");
watch(() => props.ceilings?.timeout_s, (s) => { if (s) minutes.value = String(queueMinutes(s)); }, { immediate: true });
const bounds = computed(() => (props.ceilings ? { min: Math.ceil(props.ceilings.timeout_min / 60), max: Math.floor(props.ceilings.timeout_max / 60) } : { min: 1, max: 1440 }));
const askable = computed(() => {
  const n = Number(minutes.value);
  return Number.isInteger(n) && n >= bounds.value.min && n <= bounds.value.max && n * 60 !== props.ceilings?.timeout_s;
});
const gio = ref("");
watch(() => props.ceilings?.mem_mib, (m) => { if (m !== undefined) gio.value = String(m / 1024); }, { immediate: true });
const memMib = computed(() => (gio.value.trim() === "" ? NaN : Math.round(Number(gio.value) * 1024)));
const memAskable = computed(() => {
  const c = props.ceilings;
  const n = memMib.value;
  return !!c && Number.isInteger(n) && (n === 0 || (n >= c.mem_min_mib && n <= c.mem_max_mib)) && n !== c.mem_mib;
});
const hold = computed<"bad" | "warn">(() => (props.ceilings?.hold_at === "warn" ? "warn" : "bad"));
const HOLDS = [{ id: "bad", label: "À bad", hint: "Retenir quand la machine est saturée" }, { id: "warn", label: "Dès warn", hint: "Retenir dès que la machine est chargée" }] as const;
</script>

<template>
  <BaseFold title="Réglages de la file" icon="i-lucide-sliders-horizontal">
    <p v-if="!ceilings" class="rail-note" data-test="queue-ceilings-none">Les réglages ne se lisent pas : la passerelle ne répond pas.</p>
    <template v-else>
      <div class="queue-set">
        <p class="queue-set__label">Jobs à la fois</p>
        <div class="queue-set__row">
          <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" aria-label="Un job de moins à la fois" :disabled="busy || ceilings.cap <= ceilings.cap_min" data-test="queue-cap-less" @click="emit('set', { cap: ceilings.cap - 1 })" />
          <span class="num queue-set__value" data-test="queue-cap">{{ ceilings.cap }}</span>
          <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" aria-label="Un job de plus à la fois" :disabled="busy || ceilings.cap >= ceilings.cap_max" data-test="queue-cap-more" @click="emit('set', { cap: ceilings.cap + 1 })" />
        </div>
        <p class="queue-set__source" data-test="queue-cap-source">{{ queueSourceWords(ceilings.cap_source) }}</p>
        <UButton v-if="ceilings.cap_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-cap-reset" @click="emit('reset', ['cap'])">Remettre la valeur de l'environnement</UButton>
      </div>

      <div class="queue-set">
        <p class="queue-set__label">Délai d'un job, en minutes</p>
        <div class="queue-set__row">
          <UInput v-model="minutes" type="number" size="sm" class="queue-set__minutes" :min="bounds.min" :max="bounds.max" aria-label="Délai d'un job, en minutes" data-test="queue-timeout" />
          <UButton color="neutral" size="xs" label="Appliquer" :disabled="busy || !askable" data-test="queue-timeout-apply" @click="emit('set', { timeout_s: Number(minutes) * 60 })" />
        </div>
        <p class="queue-set__source" data-test="queue-timeout-source">de {{ bounds.min }} min à {{ bounds.max }} min · {{ queueSourceWords(ceilings.timeout_source) }}</p>
        <UButton v-if="ceilings.timeout_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-timeout-reset" @click="emit('reset', ['timeout'])">Remettre la valeur de l'environnement</UButton>
      </div>

      <div class="queue-set">
        <p class="queue-set__label">Mémoire d'un job, en Gio</p>
        <div class="queue-set__row">
          <UInput v-model="gio" type="number" step="any" size="sm" class="queue-set__minutes" min="0" :max="ceilings.mem_max_mib / 1024" aria-label="Mémoire d'un job, en Gio" data-test="queue-mem" />
          <UButton color="neutral" size="xs" label="Appliquer" :disabled="busy || !memAskable" data-test="queue-mem-apply" @click="emit('set', { mem_mib: memMib })" />
        </div>
        <p class="queue-set__source" data-test="queue-mem-source">0 : sans limite · de {{ queueGio(ceilings.mem_min_mib) }} à {{ queueGio(ceilings.mem_max_mib) }} · {{ queueSourceWords(ceilings.mem_source) }}</p>
        <UButton v-if="ceilings.mem_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-mem-reset" @click="emit('reset', ['mem'])">Remettre la valeur de l'environnement</UButton>
      </div>

      <div class="queue-set">
        <p class="queue-set__label">La file est retenue par la machine</p>
        <BaseSegmented :model-value="hold" :options="HOLDS" label="Niveau de la machine qui retient la file" data-test="queue-hold" @update:model-value="(v) => emit('set', { hold_at: v })" />
        <p class="queue-set__source" data-test="queue-hold-source">{{ queueSourceWords(ceilings.hold_at_source) }}</p>
        <UButton v-if="ceilings.hold_at_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-hold-reset" @click="emit('reset', ['hold_at'])">Remettre la valeur de l'environnement</UButton>
      </div>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="queue-ceilings-failure">{{ failure }}</BaseNotice>
    </template>
  </BaseFold>
</template>
