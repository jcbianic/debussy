<script setup lang="ts">
// The Home, where `/`, the brand and the login lead. It answers the Director's one question on arrival: what is expected of me, and does it
// run without me? The threads (the conversations held off the boards) are the page, beside the boards' lines; « À traiter » keeps what the instance says waits, and the cards of a board whose line or threads could not be read; the band above says what awaits, what runs and whether it runs.
// The band above carries the light, the counters and the quota; a new instance (nothing yet) is told how to start by the setup region the layout hands over (ADR 0117), and when nothing awaits the band says so.
// It takes what the layout reads (useHome: the shell names no brick) and computes no rule of the domain; the acts with a stake stay on their pages.
definePageMeta({ crumbs: [{ label: tk("shell.home.title") }] });
const { t } = useI18n();
useHead({ title: () => t("shell.home.title") });
const home = useHome();
const now = useNow();
</script>

<template>
  <AppPage>
    <template #title>{{ $t('shell.home.title') }}</template>
    <template #meta><span v-if="home.total.value" class="num" data-test="home-total">{{ $t('shell.home.total', { n: home.total.value }) }}</span></template>
    <div class="home">
      <HomeBand :band="home.band.value" :health="home.health.value" :filter="home.filter.value" :loading="home.loading.value" @filter="home.pick">
        <template #demand><UButton icon="i-lucide-plus" :label="$t('shell.home.demand.open')" size="sm" data-test="home-demand-open" @click="home.openDemand()" /></template>
      </HomeBand>
      <component :is="home.setup" v-if="home.setup" mode="home" />
      <template v-if="!home.fresh.value">
        <div class="home__body">
          <HomeThreads :view="home.threadView.value" :scope="home.scope.value" :types="home.types.value" :read="home.listRead.value" :hand="home.handGroups.value" :folded="home.folded.value" :notices="home.listNotices.value" :composing="home.composing.value" :fresh="home.made.value" :pulls="home.pulls.value" :busy="home.answering.value"
                       @scope="home.setScope" @type="home.toggleType" @types="home.allTypes" @fold="home.fold" @open="home.openThread" @page="home.pageThread" @act="home.act" />
          <div class="home__side">
            <HomeBoards :lines="home.boardLines.value" :read="home.boardsRead.value" :unfolded="home.unfolded.value" :now="now" :answering="home.answering.value" @unfold="home.unfold" @reply="home.answer" @resume="home.resumeBoard" />
          </div>
        </div>
        <HomeAwaiting v-if="!home.calm.value || home.answered.value.length" :groups="home.groups.value" :items="home.items.value" :cards="home.cards.value" :attention="home.attention.value" :now="now" :relaunching="home.relaunching.value" :refused-at="home.refusedAt.value" :answered="home.answered.value" :answering="home.answering.value" @relaunch="home.relaunch()" @reply="home.answer" @retell="home.retell" />
      </template>
    </div>
  </AppPage>
</template>
