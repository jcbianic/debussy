<script setup lang="ts">
// La messagerie d'une session : la navigation par runs, puis le fil qui défile (le plus récent en bas, collé en bas tant qu'on y est), un
// séparateur par run, ce qui lui a été demandé (à droite), sa réponse (à gauche) avec ses appels d'outils repliés, les messages en
// attente en pointillé. Le champ de saisie est le slot `footer`. Présentateur : la lecture et les actes sont ceux de la page.
import type { Chat } from "../../utils/chat";

const props = defineProps<{ chat: Chat; now: number }>();
const scroller = ref<HTMLElement>();
const { atBottom, measure, toBottom, follow } = useStickyScroll(scroller);
const current = ref(props.chat.runs.length);
const anchors = () => [...(scroller.value?.querySelectorAll<HTMLElement>("[data-run]") ?? [])].map((el) => ({ n: Number(el.dataset.run), top: el.offsetTop }));
function onScroll() {
  measure();
  current.value = currentRun(anchors(), scroller.value?.scrollTop ?? 0, atBottom.value);
}
function jump(n: number) {
  current.value = n;  // tout de suite : un fil trop court pour défiler ne le ferait jamais changer
  const top = anchors().find((a) => a.n === n)?.top;
  if (top !== undefined) scroller.value?.scrollTo({ top: top - 8, behavior: "smooth" });
}
// Du nouveau (une relecture de la passerelle) : on reste collé en bas si on y était, et le run courant suit.
watch(() => props.chat, () => { follow(); void nextTick(onScroll); }, { flush: "post" });
const head = (sender: string, at: string, more = "") => `${sender} · ${shortTime(at)}${more}`;
const empty = computed(() => !props.chat.runs.length && !props.chat.queue.length);
</script>

<template>
  <section class="chat" data-test="thread">
    <SessionRunNav :runs="chat.runs" :current="current" :now="now" @jump="jump" />
    <div ref="scroller" class="chat__scroll" data-test="chat" @scroll="onScroll">
      <BaseEmpty v-if="empty">Rien n'a encore été dit.</BaseEmpty>
      <div v-for="r in chat.runs" :key="r.id" class="chat__run">
        <span class="chat__anchor" :data-run="r.n" />
        <div class="chat__sep"><span>run {{ r.n }} · {{ duration(r.start, r.end, now) }}<template v-if="r.turns"> · {{ r.turns }} tour{{ r.turns > 1 ? "s" : "" }}</template></span></div>
        <BaseBubble v-for="m in r.asked" :key="m.id ?? m.at" side="out" :head="head(m.sender_name, m.at)" data-test="bubble">{{ m.body }}</BaseBubble>
        <BaseBubble side="in" :head="`run ${r.n}${r.end ? ' · ' + shortTime(r.end) : ''}`" :typing="r.live" :tone="statusTone(r.status) === 'bad' ? 'bad' : undefined" data-test="bubble">
          <p v-for="(say, i) in r.says" :key="i" class="chat__say">{{ say }}</p>
          <span v-if="r.result">{{ r.result }}</span>
          <span v-else-if="!r.live && !r.says.length && !r.tools.length" class="chat__say">{{ r.status }}</span>
          <SessionTools :tools="r.tools" />
        </BaseBubble>
      </div>
      <BaseBubble v-for="m in chat.queue" :key="m.id ?? m.at" side="out" wait :head="head(m.sender_name, m.at, ' · lu par le prochain run')" data-test="bubble">{{ m.body }}</BaseBubble>
    </div>
    <UButton v-if="!atBottom" class="chat__down" size="sm" variant="outline" color="neutral" icon="i-lucide-arrow-down" label="Plus récent" @click="toBottom(true)" />
    <div class="chat__footer"><slot name="footer" /></div>
  </section>
</template>
