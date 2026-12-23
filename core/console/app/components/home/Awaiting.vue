<script setup lang="ts">
import type { Schemas } from "~/utils/gateway.gen";
import type { HomeGroup, HomeRead } from "~/utils/home";
import type { AskReply } from "~/utils/receipt";

const props = withDefaults(defineProps<{ groups: readonly HomeGroup[]; items: readonly Schemas["Attention"][]; cards: HomeRead; attention: HomeRead; clock: () => number; relaunching?: boolean; refusedAt?: string; answered?: readonly Schemas["AnsweredCard"][]; answering?: boolean }>(), { relaunching: false, refusedAt: "", answered: () => [], answering: false });
const emit = defineEmits<{ relaunch: []; reply: [card: number, reply: AskReply]; retell: [card: number, line: number] }>();
const questioned = (a: Schemas["AwaitingCard"]) => a.word === "asks" && a.waiting.length > 0;
const receiptNow = computed(() => receiptAt(props.answered.map((a) => a.receipt), props.clock()));   // moves only when a receipt's lost_at or until comes
const shown = computed(() => props.answered.filter((a) => !receiptView(a.receipt, receiptNow.value).hidden));
const attentionTo = (a: Schemas["Attention"]) => (a.act === "open" && a.session ? sessionPath({ id: a.session }) : "/instance");
const { t } = useI18n();
const { lasting } = useFormat();
const tongue = useTongue();
const { zone, hour } = useFormat();
// What it says of time, from the page's clock: a tick draws again only the words it changed.
const waited = computed<Record<string, string>>((before) => keepSame(before, Object.fromEntries(props.groups.flatMap((g) => g.cards).map((a) => [a.card.id, lasting(cardAge(a.since, props.clock()))]))));
const notices = computed<{ a: Schemas["Attention"]; title: string; detail: string }[]>((before) => keepSame(before, props.items.map((a) => ({ a, ...attentionWords(a, tongue.value, zone.value, props.clock()) }))));
const attentionGo = (a: Schemas["Attention"]) => (a.act === "open" ? t("shell.home.seeSession") : t("shell.home.seeInstance"));
</script>

<template>
  <section class="home-awaiting" :aria-label="t('shell.home.awaiting')" data-test="home-awaiting">
    <BaseNotice v-if="cards === 'failed'" tone="bad" icon="i-lucide-circle-alert" data-test="home-cards-failed">
      {{ t('shell.home.cardsFailed') }}
    </BaseNotice>
    <BaseNotice v-if="attention === 'failed'" tone="bad" icon="i-lucide-circle-alert" data-test="home-attention-failed">
      {{ t('shell.home.attentionFailed') }}
    </BaseNotice>
    <p v-if="cards === 'loading' || attention === 'loading'" class="home-quiet" data-test="home-loading">{{ t('shell.home.loading') }}</p>

    <article v-for="g in groups" :key="g.board.id" class="home-group" :data-tint="g.board.color || undefined" :data-test="`home-group-${g.board.id}`">
      <header class="home-group__head">
        <BaseMark :icon="g.board.icon ? `i-lucide-${g.board.icon}` : 'i-lucide-layout-dashboard'" :tint="g.board.color" />
        <h2>{{ g.board.name }}</h2>
        <BasePill tone="warn" data-test="home-group-count">{{ g.cards.length }}</BasePill>
        <BasePill v-if="g.late" tone="bad" outline data-test="home-group-late">{{ t('shell.home.late', { n: g.late }) }}</BasePill>
      </header>
      <ul class="home-list">
        <li v-for="a in g.cards" :key="a.card.id">
          <div v-if="questioned(a)" class="home-row home-row--asks" :data-late="a.late || undefined" :data-test="`home-card-${a.card.id}`">
            <span class="home-row__text"><b>{{ a.card.title }}</b><span class="num">{{ t('shell.home.since', { id: a.card.id, span: waited[a.card.id]! }) }}</span></span>
            <NuxtLink :to="cardPath(a.card)" class="home-row__go" data-test="home-card-see">{{ t('shell.home.answers.see', { id: a.card.id }) }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
            <BaseQuestion v-for="w in a.waiting" :key="w.id" :line="w" :busy="answering" @reply="(r) => emit('reply', a.card.id, r)" />
          </div>
          <NuxtLink v-else :to="cardPath(a.card)" class="home-row" :data-late="a.late || undefined" :data-test="`home-card-${a.card.id}`">
            <span class="home-row__text"><b>{{ a.card.title }}</b><span class="num">{{ t('shell.home.since', { id: a.card.id, span: waited[a.card.id]! }) }}</span><span v-if="a.why" data-test="home-card-why">{{ a.why }}</span></span>
            <span class="home-row__go" data-test="home-card-gesture">{{ homeGesture(a, tongue) }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></span>
          </NuxtLink>
        </li>
      </ul>
    </article>

    <article v-if="shown.length" class="home-group" data-test="home-answers">
      <header class="home-group__head">
        <BaseMark icon="i-lucide-send" />
        <h2>{{ t('shell.home.answers.title') }}</h2>
        <BasePill tone="warn">{{ shown.length }}</BasePill>
      </header>
      <ul class="home-list">
        <li v-for="a in shown" :key="a.receipt.line" class="home-row home-row--answer" :data-test="`home-answer-${a.card.id}`">
          <span class="home-row__text"><b>{{ a.card.title }}</b><span class="num">{{ t('shell.home.answers.see', { id: a.card.id }) }}</span></span>
          <BaseAnswerReceipt :receipt="a.receipt" :now="receiptNow" :busy="answering" @retell="(line) => emit('retell', a.card.id, line)" />
        </li>
      </ul>
    </article>

    <article v-if="items.length" class="home-group" data-test="home-instance">
      <header class="home-group__head">
        <BaseMark icon="i-lucide-box" />
        <h2>{{ t('shell.home.instance') }}</h2>
        <BasePill tone="warn">{{ items.length }}</BasePill>
      </header>
      <ul class="home-list">
        <li v-for="{ a, title, detail } in notices" :key="a.kind">
          <div v-if="a.kind === 'quota'" class="home-row" :data-tone="a.tone" data-test="home-attention-quota">
            <span class="home-row__text"><b>{{ title }}</b><span v-if="detail">{{ detail }}</span><span v-if="refusedAt" class="home-row__refused num" data-test="home-quota-refused">{{ t('shell.attention.quota.refused', { at: hour(refusedAt) }) }}</span></span>
            <span class="home-row__acts">
              <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="relaunching ? t('shell.home.relaunching') : t('shell.home.relaunch')" :loading="relaunching" :disabled="relaunching" data-test="home-quota-relaunch" @click="emit('relaunch')" />
              <NuxtLink to="/observability/quota" class="home-row__go" data-test="home-quota-see">{{ t('shell.home.seeQuota') }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
            </span>
          </div>
          <div v-else class="home-row" :data-tone="a.tone" :data-test="`home-attention-${a.kind}`">
            <div class="home-row__text"><b>{{ title }}</b><BaseDisclosure v-if="detail" :label="t('shell.home.details')" data-test="home-attention-details"><span>{{ detail }}</span></BaseDisclosure></div>
            <NuxtLink :to="attentionTo(a)" class="home-row__go" data-test="home-attention-go">{{ attentionGo(a) }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
          </div>
        </li>
      </ul>
    </article>
  </section>
</template>
