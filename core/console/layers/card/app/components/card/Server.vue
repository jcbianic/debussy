<script setup lang="ts">
// A card's server (ADR 0097), drawn: a bar (its state, where it listens, how long it has been starting, the way to open it in a tab, and one
// button that is always at the end) over a frame that says what the state means: what would run (off), the last line of the log
// (starting), the application's address (up: the application itself, in a sandboxed frame on the other host than the console's), the failure and the end of the log (failed). It reads nothing and
// launches nothing: the page does, from the events. The state is announced in a polite region, a failure by its notice (an alert).
import type { CardServerState } from "../../utils/cards";
import { cardServerBadge, cardServerLeft, cardServerStopped } from "../../utils/cardServer.ts";

const { t } = useI18n();
const props = defineProps<{ server: CardServerState; type: string; url: string; busy?: boolean; failure?: string; now?: number }>();
const emit = defineEmits<{ start: []; stop: []; copy: [text: string]; quote: [text: string] }>();
const state = computed(() => props.server.state);
const running = computed(() => state.value === "starting" || state.value === "up");
const label = computed(() => ({ off: t("card.server.state.off"), starting: t("card.server.state.starting"), up: t("card.server.state.up"), failed: t("card.server.state.failed") })[state.value] ?? state.value);
const action = computed(() => (running.value ? t("card.server.stop") : state.value === "failed" ? t("card.server.retry") : t("card.server.start")));
/** Where it listens, as the Director's tab reaches it: the host of the address, never the console's own. */
const where = computed(() => (props.url ? new URL(props.url).host : `127.0.0.1:${props.server.port}`));
const elapsed = computed(() => Math.min(props.server.within, Math.max(0, Math.floor(((props.now ?? Date.now()) - Date.parse(props.server.started_at)) / 1000))));
const reason = computed(() => (props.server.why === "exit" ? t("card.server.why.exit", { code: props.server.code ?? "?" }) : props.server.why === "timeout" ? t("card.server.why.timeout", { within: props.server.within }) : props.server.why === "exposed" ? t("card.server.why.exposed") : props.server.why));
/** Why it is off, in the Chantier's closed words (the Director's stop, its end of life, a verdict, the archiving, Debussy's stop, a loss). */
const stoppedKey = computed(() => (state.value === "off" ? cardServerStopped(props.server.why) : null));
const stopped = computed(() => (stoppedKey.value ? { manual: t("card.server.stopped.manual"), expired: t("card.server.stopped.expired"), verdict: t("card.server.stopped.verdict"), archive: t("card.server.stopped.archive"), stop: t("card.server.stopped.stop"), lost: t("card.server.stopped.lost") }[stoppedKey.value] ?? "" : ""));
/** The time left before its automatic stop, while it is up: orange at 5 minutes or less. */
const left = computed(() => (state.value === "up" ? cardServerLeft(props.server.until, props.now ?? Date.now()) : null));
const log = computed(() => props.server.tail.join("\n"));
/** The gap of the folder from the deposit, drawn in every state: it qualifies the folder, not the process. */
const badge = computed(() => cardServerBadge(props.server.drift));
const drift = computed(() => props.server.drift);
const n = computed(() => badge.value?.n ?? 0);
const gapLabel = computed(() => ({ at: t("card.server.drift.at"), ahead: t("card.server.drift.ahead", { n: n.value }), modified: t("card.server.drift.modified", { n: n.value }), elsewhere: t("card.server.drift.elsewhere") })[badge.value?.key ?? "at"] ?? "");
const gapTitle = computed(() => t("card.server.drift.title", { deposited: drift.value?.deposited ?? "", head: drift.value?.head ?? "" }));
/** What « Citer » hands the comment on the whole: the reason and the last five lines of the log, indented as a quotation. */
const quoted = computed(() => t("card.server.quoted", { reason: reason.value, log: props.server.tail.slice(-5).map((l) => `    ${l}`).join("\n") }));
</script>

<template>
  <section class="srv" :data-state="state" :aria-label="t('card.server.label', { name: type })" data-test="card-server">
    <div class="srv__bar" data-test="server-bar">
      <span class="srv__state" aria-live="polite" data-test="server-state">
        <span :class="state === 'starting' ? 'srv__spin' : 'srv__dot'" />{{ label }}
      </span>
      <span class="srv__facts">
        <span v-if="running" class="srv__fact mono" data-test="server-where">{{ where }}</span>
        <template v-if="state === 'starting'">
          <span class="srv__fact mono" data-test="server-elapsed">{{ t("card.server.elapsed", { n: elapsed, within: server.within }) }}</span>
          <progress class="srv__progress" :value="elapsed" :max="server.within" :aria-label="t('card.server.progress')" data-test="server-progress" />
        </template>
        <span v-if="left" class="srv__fact mono" :data-tone="left.soon ? 'warn' : undefined" data-test="server-left">{{ t("card.server.left", { n: left.min }) }}</span>
        <span v-if="stopped" class="srv__fact" data-test="server-stopped"><span class="srv__square" aria-hidden="true" />{{ stopped }}</span>
        <span v-if="state === 'failed'" class="srv__fact" data-tone="bad" data-test="server-reason">{{ reason }}</span>
      </span>
      <BasePill v-if="badge && drift" class="srv__drift" outline :tone="badge.tone" :title="gapTitle" :aria-label="gapTitle" data-test="server-drift">{{ gapLabel }}</BasePill>
      <span class="srv__end">
        <UButton v-if="state === 'up'" :href="url" target="_blank" rel="noopener noreferrer" size="sm" color="neutral" variant="ghost" trailing-icon="i-lucide-external-link" :label="t('card.server.open')" data-test="server-open" />
        <UButton type="button" size="sm" :color="running ? 'neutral' : 'primary'" :variant="running ? 'outline' : 'solid'" :loading="busy" :label="action" data-test="server-act" @click="running ? emit('stop') : emit('start')" />
      </span>
    </div>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="server-failure">{{ failure }}</BaseNotice>
    <slot name="below" />
    <div class="srv__stage" data-test="server-stage">
      <div v-if="state === 'off'" class="srv__idle" data-test="server-idle">
        <UIcon name="i-lucide-server" class="icon-l" />
        <code data-test="server-run">{{ server.run.join(" ") }}</code>
        <small class="mono" data-test="server-cwd">{{ server.cwd || "." }}</small>
      </div>
      <div v-else-if="state === 'starting'" class="srv__idle" data-test="server-live">
        <span class="srv__live">{{ server.tail.at(-1) ?? "" }}</span>
      </div>
      <iframe v-else-if="state === 'up'" class="srv__frame" :src="url" sandbox="allow-scripts allow-same-origin allow-forms allow-popups" referrerpolicy="no-referrer" :title="t('card.server.label', { name: type })" data-test="server-frame" />
      <div v-else class="srv__fail" data-test="server-failed">
        <BaseNotice tone="bad" icon="i-lucide-circle-alert">{{ t("card.server.failed", { reason }) }}</BaseNotice>
        <pre class="srv__log" tabindex="0" :aria-label="t('card.server.log')" data-test="server-log">{{ log }}</pre>
        <div class="srv__acts">
          <UButton type="button" size="xs" color="neutral" variant="outline" icon="i-lucide-copy" :label="t('card.server.copy')" data-test="server-copy" @click="emit('copy', log)" />
          <UButton type="button" size="xs" color="neutral" variant="ghost" icon="i-lucide-quote" :label="t('card.server.quote')" data-test="server-quote" @click="emit('quote', quoted)" />
        </div>
      </div>
    </div>
  </section>
</template>
