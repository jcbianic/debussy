<script setup lang="ts">
// The dashboard draws it in its panel and holds what must outlive the tab (the replay's time, the ring unfolded, the pill chosen); the page reads and acts.
import type { CardInstrumentsRead, CardRelationsRead, CardRingOpen } from "../../utils/cardRelations";
import type { CardAnswerDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardDetail, CardReply } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{
  detail: CardDetail; clock: () => number; relations?: CardRelationsRead | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>;
  telling?: boolean; told?: string; replying?: boolean; replyFailure?: string; answering?: boolean; answerFailure?: string;
}>();
const emit = defineEmits<{ want: [parties: string[]]; session: [key: string]; tab: [id: string]; tell: []; reply: [r: CardReply]; answer: [a: CardAnswers] }>();
const sessionNames = computed(() => Object.fromEntries(props.detail.agents.flatMap((a) => a.sessions.map((s) => [s.id, s.name]))));
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const joined = defineModel<string | null>("joined", { default: null });
const talkView = defineModel<"chat" | "tree" | "relations">("lecture", { default: "chat" });
const TALK_VIEWS = computed(() => [
  { id: "chat" as const, label: t("card.talk.chat") }, { id: "tree" as const, label: t("card.talk.tree"), hint: t("card.talk.treeHint") },
  { id: "relations" as const, label: t("card.talk.relations"), hint: t("card.talk.relationsHint") },
]);
// The exchange chosen, `a|b`, is the page's to hold (`v-model:pair`): the star and the tree both show it, so it stays chosen from one to the other.
const { zone } = useFormat();
const pair = defineModel<string | null>("pair", { default: null });
const centreName = defineModel<string>("centre", { default: "" });
const centre = computed(() => (props.relations ? cardRelationsCentre(props.relations, centreName.value) : ""));
const centreParty = (key: string) => props.relations?.parties.find((p) => p.key === key);
const picked = computed({
  get: () => cardPickedOf(pair.value, centre.value),
  set: (key: string | null) => { pair.value = key ? cardPairKey(centre.value, key) : null; },
});
const family = computed(() => (props.relations ? cardTree(props.relations) : null));
const enterSession = (key: string) => emit("session", cardPartySession(props.relations, key) ?? key);
const treePair = computed({
  get: () => {
    if (!family.value || !pair.value) return 0;
    const [a = "", b = ""] = pair.value.split("|"), at = pairIndex(buildPairs(family.value), a, b);
    return at < 0 ? null : at;
  },
  set: (index: number | null) => {
    const chosen = family.value && index !== null ? buildPairs(family.value)[index] : undefined;
    pair.value = chosen ? cardPairKey(chosen.a, chosen.b) : null;
  },
});
const at = defineModel<number | null>("at", { default: null });
watch(talkView, (v) => { if (v !== "relations") at.value = null; });
const end = computed(() => (props.relations ? Math.max(Date.parse(props.relations.end), props.relations.live ? props.clock() : 0) : 0));
const relationsAtTime = computed(() => (props.relations && at.value !== null ? cardRelationsAt(props.relations, at.value, centre.value) : props.relations));
const seen = computed(() => {
  if (at.value === null || !props.instruments) return props.instruments;
  const when = at.value;
  return Object.fromEntries(Object.entries(props.instruments).map(([k, v]) => [k, cardInstrumentsAt(v, when)]));
});
const readingNote = computed(() => (at.value === null ? "" : t("card.talk.readingAt", { time: cardClock(at.value, zone.value) })));
const exchange = computed(() => (relationsAtTime.value && picked.value && picked.value !== centre.value ? cardExchangeView(relationsAtTime.value, centre.value, picked.value, zone.value, props.clock(), tongue.value) : null));
const stepExchange = (by: number) => { if (relationsAtTime.value && picked.value) picked.value = cardRelationsStep(relationsAtTime.value, centre.value, picked.value, by) ?? picked.value; };
const recentre = (key: string) => {
  if (!props.relations) return;
  picked.value = null;
  centreName.value = key === props.relations.root ? "" : centreParty(key)?.name ?? "";
};
const unfolded = defineModel<CardRingOpen | null>("open", { default: null });
const pill = defineModel<string | null>("pill", { default: null });
const joinParty = (key: string | null) => { joined.value = key; if (key && key !== centre.value) picked.value = key; };
const unfold = (ring: CardRingOpen | null) => { unfolded.value = ring; pill.value = null; };
const delegate = computed(() => (picked.value && picked.value !== DIRECTOR && picked.value !== centre.value && centreParty(picked.value) ? picked.value : null));
watch(delegate, (d) => { if (unfolded.value && unfolded.value.who !== centre.value && unfolded.value.who !== d) unfold(null); });
watch(centre, () => unfold(null));
watch(() => (props.relations && talkView.value === "relations" ? [centre.value, delegate.value].filter((k): k is string => !!k && !!centreParty(k)) : []), (now, before) => {
  if (!before || now.join() !== before.join()) emit("want", now);
}, { immediate: true });
const asked = computed(() => unfolded.value ? { read: seen.value?.[unfolded.value.who], name: centreParty(unfolded.value.who)?.name ?? "" } : null);
const command = computed(() => (pill.value?.startsWith("cmd:") ? pill.value.slice(4) : null));
const tool = computed(() => (pill.value?.startsWith("tool:") ? pill.value.slice(5) : command.value ? "Bash" : null));
const up = () => { const above = props.relations ? cardRelationsUp(props.relations, centre.value) : null; if (above) recentre(above); };
const canCentre = computed(() => !!picked.value && picked.value !== DIRECTOR && centreParty(picked.value)?.kind === "assignment");
</script>

<template>
  <header class="card-panel__head">
    <BaseSegmented v-if="detail.handler" v-model="talkView" :options="TALK_VIEWS" :label="t('card.talk.view')" data-test="card-talk-view" />
    <UButton v-if="detail.handler" :to="sessionPath(detail.handler)" size="xs" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('card.talk.page')" data-test="card-talk-page" />
  </header>
  <template v-if="talkView === 'relations'">
    <BaseEmpty v-if="!detail.handler" data-test="relations-none">{{ t("card.talk.noHandlerRelations") }}</BaseEmpty>
    <BaseEmpty v-else-if="!relations" data-test="relations-loading">{{ t("card.talk.readingRelations") }}</BaseEmpty>
    <div v-else class="card-rel-host">
      <div class="card-rel" :data-open="picked !== null || unfolded !== null || joined !== null || undefined" data-test="relations-view">
      <p v-if="readingNote" class="card-rel__lecture" data-test="relations-lecture">{{ readingNote }}</p>
      <CardRelations
        :relations="relationsAtTime!" :centre="centre" :selected="picked" :joined="joined" :instruments="seen" :open="unfolded" :pill="pill" :at="at"
        @select="(k) => (picked = k === centre ? null : k)" @recentre="recentre" @up="up" @unfold="unfold" @pill="(id) => (pill = id)" @join="joinParty" @artifact="(type) => emit('tab', type)"
      >
        <template #frieze><CardRelationsReplay v-model:at="at" :relations="relations" :end="end" /></template>
      </CardRelations>
      <CardRelationsJoin v-if="joined" :name="centreParty(joined)?.name ?? ''" :session="cardPartySession(relations, joined) ?? ''" :replay="at !== null" @close="joined = null" />
      <CardRelationsInstruments v-else-if="unfolded && unfolded.kind !== 'artifacts' && asked" :name="asked.name" :kind="unfolded.kind" :read="asked.read" :command="command" :tool="tool" :replay="at !== null" @command="(c) => (pill = c ? `cmd:${c}` : null)" />
      <SessionLinkPanel v-else-if="exchange" :view="exchange" :item="null" @step="stepExchange" @close="picked = null">
        <template #actions>
          <UButton v-if="cardPartySession(relations, picked)" size="xs" color="neutral" variant="outline" icon="i-lucide-message-circle" :label="t('card.join.talkTo', { name: centreParty(picked!)?.name })" data-test="relations-join" @click="joinParty(picked)" />
          <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-git-fork" :label="t('card.talk.inTree')" data-test="relations-in-tree" @click="talkView = 'tree'" />
          <template v-if="delegate">
            <b class="card-rel__usedtitle">{{ t("card.talk.used", { name: centreParty(delegate)?.name }) }}</b>
            <UButton
              v-for="k in (['mcp', 'tools', 'skills'] as const)" :key="k" size="xs" color="neutral" variant="outline" :icon="k === 'tools' ? 'i-lucide-wrench' : k === 'mcp' ? 'i-lucide-plug' : 'i-lucide-zap'"
              :label="k === 'tools' ? t('card.talk.tools', { summary: cardInstrumentsSummary(seen?.[delegate], k, tongue, at !== null) }) : k === 'mcp' ? t('card.talk.mcp', { summary: cardInstrumentsSummary(seen?.[delegate], k, tongue, at !== null) }) : t('card.talk.skills', { summary: cardInstrumentsSummary(seen?.[delegate], k, tongue, at !== null) })" data-test="relations-used" :data-kind="k" @click="unfold({ who: delegate, kind: k })"
            />
          </template>
          <UButton v-if="canCentre" size="xs" color="neutral" variant="outline" icon="i-lucide-crosshair" :label="t('card.talk.centreOn', { name: centreParty(picked!)?.name })" data-test="relations-centre-on" @click="recentre(picked!)" />
        </template>
      </SessionLinkPanel>
      <CardRelationsSummary v-else :relations="relationsAtTime!" :centre="centre" :names="sessionNames" @select="(k) => (picked = k)" @contact="(from, k) => { recentre(from); picked = k; }" />
    </div>
    </div>
  </template>
  <template v-else-if="talkView === 'tree' && detail.handler">
    <SessionTreeView v-if="family" v-model:pair="treePair" :tree="family" :clock="clock" inline @enter="enterSession" />
    <BaseEmpty v-else>{{ t("card.talk.readingTree") }}</BaseEmpty>
  </template>
  <CardTalkAsks v-else v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" :detail="detail" :clock="clock" :telling="telling ?? false" :told="told ?? ''" :replying="replying ?? false" :reply-failure="replyFailure ?? ''" :answering="answering ?? false" :answer-failure="answerFailure ?? ''" @tell="emit('tell')" @reply="(r) => emit('reply', r)" @answer="(a) => emit('answer', a)" />
</template>
