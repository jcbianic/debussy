<script setup lang="ts">
// The talk tab of a card's page: the conversation with its handler and what to tell it; the tree of the card; or its relations as a star,
// with the exchange chosen, the conversation joined, what a party used and the replay. The dashboard draws it in its panel and holds what
// must outlive the tab (the replay's time, the ring unfolded, the pill chosen); the page reads and acts.
import type { CardInstrumentsRead, CardRelationsRead, CardRingOpen } from "../../utils/cardRelations";
import type { CardAnswerDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardDetail, CardReply } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{
  detail: CardDetail; now: number; relations?: CardRelationsRead | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>; chat?: Chat | null;
  join?: { chat: Chat | null; session: { status: Parameters<typeof isOngoing>[0]; archived: boolean } | null; busy: boolean; failure: string };
  telling?: boolean; told?: string; replying?: boolean; replyFailure?: string; answering?: boolean; answerFailure?: string;
}>();
const emit = defineEmits<{ want: [parties: string[]]; session: [key: string]; tab: [id: string]; joinTell: []; tell: []; reply: [r: CardReply]; answer: [a: CardAnswers] }>();
const sessionNames = computed(() => Object.fromEntries(props.detail.agents.flatMap((a) => a.sessions.map((s) => [s.id, s.name]))));   // the sessions of the card, by id, to say them by name
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
// The party whose conversation is joined from the star (its key; null: none), and the draft written to it: the page holds both.
const joined = defineModel<string | null>("joined", { default: null });
const joinMessage = defineModel<string>("joinMessage", { default: "" });
const joinFiles = defineModel<File[]>("joinFiles", { default: () => [] });
// The view of the talk tab (the page keeps it in the address), and the exchange chosen in the Relations view (null: none).
const talkView = defineModel<"chat" | "tree" | "relations">("lecture", { default: "chat" });
const TALK_VIEWS = computed(() => [
  { id: "chat" as const, label: t("card.talk.chat") }, { id: "tree" as const, label: t("card.talk.tree"), hint: t("card.talk.treeHint") },
  { id: "relations" as const, label: t("card.talk.relations"), hint: t("card.talk.relationsHint") },
]);
// The exchange chosen, `a|b`, is the page's to hold (`v-model:pair`): the star and the tree both show it, so it stays chosen from one to the other.
const { zone } = useFormat();
const pair = defineModel<string | null>("pair", { default: null });
// The centre of the star is asked by the page from the address (`?centre=`, an assignment's name; "" the handler, and so a name nobody bears).
const centreName = defineModel<string>("centre", { default: "" });
const centre = computed(() => (props.relations ? cardRelationsCentre(props.relations, centreName.value) : ""));
const centreParty = (key: string) => props.relations?.parties.find((p) => p.key === key);
// What the star calls its choice: the other end of the pair, when the pair is the centre's.
const picked = computed({
  get: () => cardPickedOf(pair.value, centre.value),
  set: (key: string | null) => { pair.value = key ? cardPairKey(centre.value, key) : null; },
});
// The tree is the same reading, drawn as columns and arrows; its pair is the index among its pairs of the one chosen (the first when none is).
const family = computed(() => (props.relations ? cardTree(props.relations) : null));
// A node of the tree is an assignment, which may have had several sessions: a click opens the one of its latest run.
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
// The replay: the time of the frieze's cursor (ms; null is the card as it is), and the card and its tools as they stood then: the star, its panel and
// its pills all read these; the brick's `states` give each state at that time.
const at = defineModel<number | null>("at", { default: null });
watch(talkView, (v) => { if (v !== "relations") at.value = null; });
const end = computed(() => (props.relations ? Math.max(Date.parse(props.relations.end), props.relations.live ? props.now : 0) : 0));
const relationsAtTime = computed(() => (props.relations && at.value !== null ? cardRelationsAt(props.relations, at.value, centre.value) : props.relations));
const seen = computed(() => {
  if (at.value === null || !props.instruments) return props.instruments;
  const when = at.value;
  return Object.fromEntries(Object.entries(props.instruments).map(([k, v]) => [k, cardInstrumentsAt(v, when)]));
});
const readingNote = computed(() => (at.value === null ? "" : t("card.talk.readingAt", { time: cardClock(at.value, zone.value) })));
const exchange = computed(() => (relationsAtTime.value && picked.value && picked.value !== centre.value ? cardExchangeView(relationsAtTime.value, centre.value, picked.value, zone.value, props.now, tongue.value) : null));
const stepExchange = (by: number) => { if (relationsAtTime.value && picked.value) picked.value = cardRelationsStep(relationsAtTime.value, centre.value, picked.value, by) ?? picked.value; };
// Moving the centre lets go of the choice; the handler is "" in the address.
const recentre = (key: string) => {
  if (!props.relations) return;
  picked.value = null;
  centreName.value = key === props.relations.root ? "" : centreParty(key)?.name ?? "";
};
// The tools and skills: one ring unfolded at a time, and the pill chosen in its column (a tool, or a command of Bash). The page reads for the parties
// asked here: the centre, and the delegate chosen.
const unfolded = defineModel<CardRingOpen | null>("open", { default: null });
const pill = defineModel<string | null>("pill", { default: null });
/** Joining a party opens its conversation and chooses it, so that closing the panel gives back its exchange. */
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
      <CardRelationsJoin
        v-if="joined && join" v-model:message="joinMessage" v-model:files="joinFiles" :name="centreParty(joined)?.name ?? ''" :session="cardPartySession(relations, joined) ?? ''" :chat="join.chat" :now="now"
        :live="!!join.session && isOngoing(join.session.status)" :archived="join.session?.archived" :replay="at !== null" :busy="join.busy" :failure="join.failure" @close="joined = null" @tell="emit('joinTell')"
      />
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
    <SessionTreeView v-if="family" v-model:pair="treePair" :tree="family" :now="now" inline @enter="enterSession" />
    <BaseEmpty v-else>{{ t("card.talk.readingTree") }}</BaseEmpty>
  </template>
  <CardTalkAsks v-else v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" :detail="detail" :chat="chat ?? null" :now="now" :telling="telling ?? false" :told="told ?? ''" :replying="replying ?? false" :reply-failure="replyFailure ?? ''" :answering="answering ?? false" :answer-failure="answerFailure ?? ''" @tell="emit('tell')" @reply="(r) => emit('reply', r)" @answer="(a) => emit('answer', a)" />
</template>
