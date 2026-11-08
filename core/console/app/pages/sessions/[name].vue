<script setup lang="ts">
// Détail d'une session : l'échange (messages et résultats des runs), les derniers pas, un message à envoyer, l'arrêt.
const route = useRoute();
const key = computed(() => String(route.params.name));
const api = useSessionsApi();
const { data, refresh, error } = await useAsyncData(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
usePolling(refresh);
useHead({ title: computed(() => `${key.value} · Debussy`) });

const text = ref("");
const failure = ref("");
const busy = ref(false);
const live = computed(() => !!data.value && isLive(data.value.session.status));

const thread = computed(() => (data.value ? buildThread(data.value) : []));

async function send() {
  busy.value = true; failure.value = "";
  try { await api.tell(key.value, text.value); text.value = ""; await refresh(); } catch (e) { failure.value = errorText(e); } finally { busy.value = false; }
}
async function stop() {
  busy.value = true; failure.value = "";
  try { await api.stop(key.value); await refresh(); } catch (e) { failure.value = errorText(e); } finally { busy.value = false; }
}
async function close() {
  busy.value = true; failure.value = "";
  try { await api.stop(key.value, "fermée depuis la console"); await navigateTo("/"); } catch (e) { failure.value = errorText(e); } finally { busy.value = false; }
}
</script>

<template>
  <div class="page">
    <p v-if="error" class="status bad" role="alert"><UIcon name="i-lucide-unplug" class="size-4" />Session introuvable : {{ key }}</p>
    <template v-else-if="data">
      <header class="phead">
        <div class="ttl">
          <h1>{{ data.session.name }}</h1>
          <p class="pmeta num"><span class="mono" data-test="id">{{ data.session.id }}</span><span>owner {{ data.session.owner }}</span><span>fil {{ data.session.thread || "—" }}</span><span>{{ data.session.cwd || "—" }}</span><span>{{ data.session.model }}</span><span>${{ data.session.cost_usd.toFixed(2) }}</span></p>
        </div>
        <div class="act">
          <span class="st" :data-status="data.session.status" data-test="status">{{ data.session.status }}</span>
          <UButton v-if="isRunning(data.session.status)" color="error" variant="outline" label="Arrêter" icon="i-lucide-square" :loading="busy" @click="stop" />
          <UButton v-if="!data.session.closed" color="neutral" variant="outline" label="Fermer" icon="i-lucide-archive" :loading="busy" @click="close" />
          <span v-else class="st">fermée</span>
        </div>
      </header>

      <ol class="thread" data-test="thread" role="list">
        <li v-for="(e, i) in thread" :key="i" class="msg" :data-kind="e.kind">
          <div class="mh">{{ e.who }} · {{ shortTime(e.at) }}<template v-if="e.state === 'pending'"> · en attente</template></div>
          <div class="mb">{{ e.body }}</div>
        </li>
      </ol>

      <section v-if="data.steps.length" class="steps">
        <h2>Derniers pas</h2>
        <ul data-test="steps" role="list"><li v-for="(s, i) in data.steps" :key="i"><code>{{ s.kind }}</code>{{ s.text }}</li></ul>
      </section>

      <form v-if="!data.session.closed" class="say" @submit.prevent="send">
        <UTextarea v-model="text" class="w-full" :rows="3" :placeholder="live ? 'Le message sera lu par le prochain run…' : 'Écrire à la session…'" data-test="message" />
        <p v-if="failure" class="status bad" role="alert">{{ failure }}</p>
        <UButton type="submit" label="Envoyer" icon="i-lucide-send" :loading="busy" :disabled="!text.trim()" />
      </form>
    </template>
  </div>
</template>

<style scoped>
.page { padding: 24px 28px 48px; max-width: 900px; }
.phead { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 20px; }
.ttl { min-width: 0; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.15 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); overflow-wrap: anywhere; }
.pmeta { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 6px 0 0; font-size: 13px; color: var(--sk-ink2); }
.act { display: flex; align-items: center; gap: 12px; flex: none; }
.st { padding: 2px 10px; border-radius: 99px; background: var(--sk-sunk); font: 600 11.5px/18px var(--sk-font-mono); }
.st[data-status="running"], .st[data-status="starting"] { background: var(--sk-accent); color: var(--sk-on-accent); }
.st[data-status="done"] { color: var(--sk-ok); } .st[data-status="failed"], .st[data-status="lost"] { color: var(--sk-bad); }
.status { padding: 10px 14px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-raised); display: flex; align-items: center; gap: 8px; }
.status.bad { border-color: var(--sk-bad); color: var(--sk-bad); }
.thread { list-style: none; margin: 0 0 24px; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.msg { padding: 12px 16px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-raised); }
.msg[data-kind="result"] { background: var(--sk-surface); border-left: 3px solid var(--sk-accent); }
.mh { margin-bottom: 4px; font: 11.5px var(--sk-font-mono); color: var(--sk-ink2); }
.mb { white-space: pre-wrap; overflow-wrap: anywhere; }
.steps { margin-bottom: 24px; }
.steps h2 { margin: 0 0 8px; font: 600 10.5px/1 var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.steps ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--sk-ink2); }
.steps li { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.steps code { margin-right: 8px; padding: 1px 6px; border-radius: var(--sk-radius); background: var(--sk-sunk); font: 600 11px var(--sk-font-mono); }
.say { display: flex; flex-direction: column; gap: 10px; align-items: flex-start; }
.say > :first-child { width: 100%; }
</style>
