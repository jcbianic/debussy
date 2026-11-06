<script setup lang="ts">
import type { ExtensionView } from "../../contract-guildery/extensions";
import { deptSubject, newThreadId, sendCommand } from "~/utils/mail";
import { rowActions, setupShown } from "~/utils/extensions";
import { SWITCHES } from "~/utils/switches";
import { diagnosisAgent, voiceDiagnosis } from "~/utils/voiceDiagnosis";
// Réglages › Extensions : les modules de l'instance lus au cœur, chacun allumé ou non. Discord et le VPN se coupent et se rallument sur leur ligne ; la voix dit
// ce qui est installé, lance son installation ou la désinstalle (après confirmation), et se coupe et se rallume (rien n'est effacé).
const { view, error, canInstall, installing, switching, removing, busy, install, setSwitch, setVoice, removeVoice } = useExtensions();
const toast = useToast();
const actions = (e: ExtensionView) => rowActions(e, view.value?.commands ?? []);
async function toggle(e: ExtensionView, enabled: boolean) {
  confirmingCut.value = "";
  const c = actions(e).switch!.command;
  if (c.kind !== "switch-set") return;
  const r = await setSwitch(c.name, enabled);
  toast.add(r.ok ? { title: enabled ? SWITCHES[c.name].resume : SWITCHES[c.name].cut, icon: "i-lucide-check", color: "success" } : { title: L.switches.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
async function toggleVoice(enabled: boolean) {
  failure.value = await setVoice(enabled);
}
const mail = useMail();
const router = useRouter();
onMounted(() => { void mail.refresh(); });
// Le diagnostic : une conversation avec AIOps s'il y en a un dans cette instance, sinon avec le Maestro, ouverte avec ce que la page sait.
const agent = computed(() => diagnosisAgent(mail.view.value?.recipients ?? []));
const canDiagnose = computed(() => mail.can("mail-send") && !!agent.value);
const diagnosing = ref(false);
async function diagnose(e: ExtensionView) {
  const to = agent.value;
  if (!e.voice || !to || diagnosing.value) return;
  diagnosing.value = true;
  failure.value = "";
  const id = newThreadId(deptSubject(to), new Date());
  const b = sendCommand(to, voiceDiagnosis(e.voice, to), id, { noteRequired: L.mail.empty, tooLong: L.mail.tooLong, empty: L.mail.empty });
  const r = b.ok ? await mail.send(b.command, id) : null;
  diagnosing.value = false;
  if (!b.ok) failure.value = b.error;
  else if (r && !r.ok) failure.value = `${L.mail.failed} · ${mail.said(r)}`;
  else await router.push({ path: "/conversations", query: { t: id } });
}
const confirming = ref(false);
const confirmingRemove = ref(false);
const confirmingCut = ref("");
const failure = ref("");
const voix = (e: ExtensionView) => e.voice;
async function go() {
  confirming.value = false;
  failure.value = await install();
}
async function goRemove() {
  confirmingRemove.value = false;
  failure.value = await removeVoice();
}
const SETUP_LABEL = { idle: "", running: "Installation en cours…", done: "Installation terminée.", failed: "Installation en échec." };
const mark = (ok: boolean) => (ok ? "installée" : "non installée");
</script>

<template>
  <section class="sec" aria-label="Extensions">
    <p class="lead">Les extensions de cette instance. Discord et l'accès distant (VPN) se coupent et se rallument ici ; un module coupé par <code>MODULES_OFF</code> de guildery.conf ne se rallume que dans ce fichier. La voix s'installe, se désinstalle, se coupe et se rallume ici.</p>
    <p v-if="error" class="err" role="alert">Les extensions n'ont pas pu être lues : {{ error }}</p>
    <p v-else-if="!view" class="lead">Lecture des extensions…</p>
    <div v-for="e in view?.extensions ?? []" :key="e.id" class="ext">
      <div class="row">
        <div class="fl"><b>{{ e.label }}</b><small>{{ e.owner === 'guildery' ? 'Fournie par le moteur' : `Propre à l'instance ${e.owner}` }}{{ e.switchable ? '' : ' · sans interrupteur' }}</small></div>
        <div class="gest">
          <template v-if="actions(e).switch">
            <UButton v-if="confirmingCut !== e.id" :label="actions(e).switch!.label" :icon="actions(e).switch!.enabled ? 'i-lucide-power' : 'i-lucide-power-off'" color="neutral" variant="outline" size="sm" :loading="busy[e.id]" @click="actions(e).switch!.confirm ? confirmingCut = e.id : toggle(e, actions(e).switch!.enabled)" />
            <template v-else>
              <p class="note" role="alert">{{ actions(e).switch!.confirm }}</p>
              <UButton label="Confirmer : couper l'accès distant" icon="i-lucide-power-off" color="warning" size="sm" @click="toggle(e, false)" />
              <UButton label="Annuler" color="neutral" variant="ghost" size="sm" @click="confirmingCut = ''" />
            </template>
          </template>
          <UButton v-if="actions(e).voice" :label="actions(e).voice!.label" :icon="actions(e).voice!.enabled ? 'i-lucide-mic' : 'i-lucide-mic-off'" color="neutral" variant="outline" size="sm" :loading="switching" @click="toggleVoice(actions(e).voice!.enabled)" />
          <UBadge :label="e.on ? 'active' : 'coupée'" :color="e.on ? 'success' : 'neutral'" variant="subtle" />
        </div>
      </div>
      <p v-if="actions(e).note" class="note">{{ actions(e).note }}</p>

      <div v-if="voix(e)" class="voice">
        <p class="st">Dictée (Whisper) <b :data-ok="voix(e)!.dictation || undefined">{{ mark(voix(e)!.dictation) }}</b> · Lecture à voix haute (Piper, trois voix) <b :data-ok="voix(e)!.reading || undefined">{{ mark(voix(e)!.reading) }}</b></p>
        <p v-if="voix(e)!.gpu" class="note">{{ voix(e)!.gpu }}. La dictée a besoin d'un GPU NVIDIA libre ; la lecture bascule sur le processeur.</p>
        <p v-if="voix(e)!.error" class="err">bin/voice ne répond pas : {{ voix(e)!.error }}</p>
        <p class="note">S'installe dans <code>{{ voix(e)!.dir || 'VOICE_DIR' }}</code> : environnement Python, modèle Whisper et trois voix, plusieurs Go à télécharger.</p>

        <div v-if="canInstall && actions(e).install !== false && !(voix(e)!.dictation && voix(e)!.reading) && voix(e)!.setup.state !== 'running'" class="act">
          <UButton v-if="!confirming" :label="voix(e)!.setup.state === 'failed' ? 'Réessayer l\'installation' : 'Installer la voix'" icon="i-lucide-download" :loading="installing" @click="confirming = true" />
          <template v-else>
            <UButton label="Confirmer : lancer l'installation" icon="i-lucide-check" color="warning" @click="go" />
            <UButton label="Annuler" color="neutral" variant="ghost" @click="confirming = false" />
          </template>
        </div>
        <div v-if="actions(e).remove" class="act">
          <UButton v-if="!confirmingRemove" :label="actions(e).remove!.label" icon="i-lucide-trash-2" color="neutral" variant="outline" :loading="removing" @click="confirmingRemove = true" />
          <template v-else>
            <p class="note" role="alert">{{ actions(e).remove!.confirm }}</p>
            <UButton label="Confirmer : désinstaller la voix" icon="i-lucide-trash-2" color="error" @click="goRemove" />
            <UButton label="Annuler" color="neutral" variant="ghost" @click="confirmingRemove = false" />
          </template>
        </div>
        <div v-if="canDiagnose && !(voix(e)!.dictation && voix(e)!.reading) && voix(e)!.setup.state !== 'running'" class="act">
          <UButton :label="L.voice.diagnose" icon="i-lucide-message-square-more" color="neutral" variant="subtle" :loading="diagnosing" @click="diagnose(e)" />
          <small class="note">{{ L.voice.diagnoseHint }}</small>
        </div>
        <p v-if="failure" class="err" role="alert">{{ failure }}</p>

        <div v-if="setupShown(voix(e)!)" class="run" role="status">
          <p class="st"><UIcon :name="voix(e)!.setup.state === 'running' ? 'i-lucide-loader' : voix(e)!.setup.state === 'done' ? 'i-lucide-check' : 'i-lucide-triangle-alert'" class="size-4" />
            {{ SETUP_LABEL[voix(e)!.setup.state] }}</p>
          <pre class="mono">{{ voix(e)!.setup.tail.join('\n') }}</pre>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.sec { display: flex; flex-direction: column; }
.lead { margin: 4px 0 14px; max-width: 80ch; color: var(--sk-ink2); font-size: 14px; }
.ext { padding: 16px 0; border-top: 1px solid var(--sk-line); display: flex; flex-direction: column; gap: 10px; }
.row { display: flex; justify-content: space-between; align-items: center; gap: 24px; }
.gest { display: flex; align-items: center; gap: 10px; }
.fl { display: flex; flex-direction: column; gap: 3px; } .fl b { font-size: 14px; } .fl small { font-size: 12.5px; color: var(--sk-ink3); }
.voice { display: flex; flex-direction: column; gap: 8px; max-width: 80ch; }
.st { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 13.5px; } .st b { color: var(--sk-ink3); } .st b[data-ok] { color: var(--sk-ok, #1a7f4b); }
.note { margin: 0; font-size: 12.5px; color: var(--sk-ink3); } code { font-size: 12.5px; color: var(--sk-ink2); }
.act { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.err { margin: 0; font-size: 12.5px; color: var(--sk-bad, #b3261e); }
.run pre { margin: 6px 0 0; padding: 10px 12px; max-height: 220px; overflow: auto; background: var(--sk-sunk); border-radius: var(--sk-radius); font-size: 12px; white-space: pre-wrap; word-break: break-word; }
</style>
