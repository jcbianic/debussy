<script setup lang="ts">
const { gw, instance } = useConsole();
const name = computed(() => brandNameOf(gw.snapshot.value));
useHead({ title: computed(() => `Instance · ${name.value}`) });
const { levers, setMaxRunning } = useControl();
const skin = useSkin();
const presenceOn = usePresencePref();
const colorMode = useColorMode();
const toast = useToast();
const route = useRoute();
const tab = computed(() => String(route.query.s ?? "general"));
// Branchée sur un vrai cœur, cette page ne montre que le réel : l'apparence (réglage local de la console) et Général si le cœur annonce
// `settings-read` (lu au cœur, en lecture seule). Les extensions si le cœur annonce `extensions-registry` (modules.json, la voix). Les profils de session viennent de données simulées : on ne les affiche pas.
const live = computed(() => useState("data-source").value === "live");
const reads = computed(() => live.value && gw.provides("settings-read"));
const { rows: general, error: generalError } = useGeneralSettings(reads);
const extReal = computed(() => live.value && gw.provides("extensions-registry"));   // les extensions lues au cœur (modules.json, la voix)
const soon = computed(() => live.value && tab.value !== "skin" && !(tab.value === "general" && reads.value && !generalError.value) && !(tab.value === "ext" && extReal.value));
const soonTitle = computed(() => ({ general: "Général", profiles: "Profils de session", ext: "Extensions" } as Record<string, string>)[tab.value] ?? "Réglages");
const soonText = computed(() => tab.value === "general" && generalError.value
  ? `Le cœur n'a pas pu lire ces réglages : ${generalError.value}`
  : "Ces réglages vivent aujourd'hui dans debussy.toml et les fichiers de l'instance. Ils apparaîtront ici quand le cœur les expose.");
const exts = ref(instance.extensions.map((e) => ({ ...e })));
// Le plafond de sessions est un levier partagé avec le panneau de contrôle et la page Machine : une seule source.
const maxRunning = ref(levers.value.maxRunning);
const dirty = computed(() => maxRunning.value !== levers.value.maxRunning || exts.value.some((e, i) => e.on !== instance.extensions[i]!.on));
function save() {
  setMaxRunning(maxRunning.value, true);
  exts.value.forEach((e, i) => (instance.extensions[i]!.on = e.on));
  toast.add({ title: "Réglages enregistrés", description: "Écrits dans debussy.toml de l'instance (simulé).", icon: "i-lucide-check", color: "success" });
}
const copy = (t: string) => { navigator.clipboard?.writeText(t); toast.add({ title: "Copié", icon: "i-lucide-copy" }); };
</script>

<template>
  <div class="page">
    <header class="bar">
      <div><h1>Instance {{ name }}</h1><p v-if="!live">{{ instance.core }} · {{ instance.host }}</p></div>
      <div class="sv" v-if="dirty && !live"><span>Modifications non enregistrées</span><UButton label="Enregistrer" size="sm" @click="save" /></div>
    </header>

    <ComingSoon v-if="soon" :title="soonTitle" :text="soonText" />
    <div v-else class="content">
      <section v-if="tab === 'general' && live" class="sec" aria-label="Général">
        <p class="lead">{{ general ? "Lecture seule : la valeur effective de chaque réglage et d'où elle vient." : "Lecture des réglages…" }}</p>
        <div v-for="r in general ?? []" :key="r.key" class="field">
          <div class="fl"><b>{{ r.label }}</b><small>{{ r.doc }}</small></div>
          <div class="val"><span>{{ r.value }}</span><small class="mono">{{ r.source }}</small></div>
        </div>
      </section>

      <section v-else-if="tab === 'general'" class="sec" aria-label="Général">
        <div class="field"><div class="fl"><b>Nom</b><small>Affiché dans la sidebar et le plugin SwiftBar.</small></div><UInput :model-value="name" disabled class="w-64" /></div>
        <div class="field"><div class="fl"><b>Identifiant</b><small>Fixé à la création de l'instance.</small></div><div class="idc"><code class="mono">{{ instance.id }}</code><UButton icon="i-lucide-copy" variant="ghost" color="neutral" size="xs" aria-label="Copier l'identifiant" @click="copy(instance.id)" /></div></div>
        <div class="field"><div class="fl"><b>Console</b><small>Port local ; la console reste sur cette machine.</small></div><code class="mono">http://127.0.0.1:{{ instance.port }}</code></div>
        <div class="field"><div class="fl"><b>Compte attendu</b><small>La sonde de quota refuse un autre compte.</small></div><span>{{ instance.quota.account }}</span></div>
        <div class="field danger"><div class="fl"><b>Redémarrer le cœur</b><small>Reprend les sessions sans perte de file.</small></div><UButton label="Redémarrer" icon="i-lucide-rotate-cw" color="neutral" variant="outline" @click="toast.add({ title: 'Redémarrage demandé (simulé)', icon: 'i-lucide-info' })" /></div>
      </section>

      <section v-else-if="tab === 'skin'" class="sec" aria-label="Apparence">
        <p class="lead">Chaque instance choisit son skin : une peau de jetons, jamais une autre structure.</p>
        <div class="skins">
          <button v-for="s in SKINS" :key="s.id" type="button" class="skin" :aria-pressed="skin === s.id" @click="skin = s.id">
            <span class="swatch" :data-skin-preview="s.id"><i /><i /><i /><i /></span>
            <b>{{ s.label }}</b><small>{{ s.note }}</small>
          </button>
        </div>
        <div class="field"><div class="fl"><b>Thème</b><small>Suit le système par défaut.</small></div><USelect v-model="colorMode.preference" :items="[{ label: 'Clair', value: 'light' }, { label: 'Sombre', value: 'dark' }, { label: 'Système', value: 'system' }]" class="w-40" /></div>
        <div class="field"><div class="fl"><b>Présence</b><small>Cet appareil signale au cœur que tu es là (le nom de la page et « actif », rien de ce que tu écris ni de ce que tu cliques), pour ne te relancer que lorsque tu es à la console.</small></div><USwitch v-model="presenceOn" aria-label="Signaler ma présence depuis cet appareil" /></div>
      </section>

      <ExtensionsPane v-else-if="tab === 'ext' && extReal" />

      <section v-else-if="tab === 'profiles'" class="sec" aria-label="Profils de session">
        <p class="lead">Ce que l'agent a le droit de faire dans une session. Chaque profil appartient à un workflow.</p>
        <table class="tbl">
          <thead><tr><th>Profil</th><th>Modèle</th><th>Tours</th><th>Budget</th><th>Délai</th><th>Mode</th><th>Droits</th></tr></thead>
          <tbody><tr v-for="p in instance.profiles" :key="p.id"><th scope="row" class="mono">{{ p.id }}</th><td>{{ p.model }}</td><td class="num">{{ p.turns }}</td><td class="num">{{ p.budget.toFixed(2) }} $</td><td>{{ p.timeout }}</td><td class="mono">{{ p.mode }}</td><td>{{ p.can }}</td></tr></tbody>
        </table>
      </section>

      <section v-else class="sec" aria-label="Extensions">
        <div v-for="e in exts" :key="e.id" class="field"><div class="fl"><b>{{ e.label }}</b><small>{{ e.note }}</small></div><USwitch v-model="e.on" :aria-label="e.label" /></div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 16px; }
.bar { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.1 var(--sk-font-display); }
.bar p { margin: 6px 0 0; font-size: 13px; color: var(--sk-ink2); }
.sv { display: flex; align-items: center; gap: 12px; padding: 6px 6px 6px 14px; border-radius: 99px; background: var(--sk-human-bg); color: var(--sk-human); font-size: 13px; font-weight: 600; }
.sec { display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); column-gap: 56px; align-content: start; }
.sec > .lead, .sec > .tbl, .sec > .skins { grid-column: 1 / -1; }
.lead { margin: 4px 0 14px; max-width: 80ch; color: var(--sk-ink2); font-size: 14px; }
.field { display: flex; justify-content: space-between; align-items: center; gap: 24px; padding: 16px 0; border-top: 1px solid var(--sk-line); }
.fl { display: flex; flex-direction: column; gap: 3px; max-width: 60ch; } .fl b { font-size: 14px; } .fl small { font-size: 12.5px; color: var(--sk-ink3); line-height: 1.4; }
.idc { display: flex; align-items: center; gap: 4px; } .idc code, .field code { font-size: 12.5px; color: var(--sk-ink2); }
.val { display: flex; flex-direction: column; align-items: flex-end; gap: 3px; max-width: 48ch; text-align: right; font-size: 14px; overflow-wrap: anywhere; } .val small { font-size: 11.5px; color: var(--sk-ink3); }
.qb { width: 260px; } .qb :deep(.q) { color: var(--sk-ink2); } .qb :deep(.v) { color: var(--sk-ink); } .qb :deep(.track) { background: var(--sk-line); }
.skins { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; margin-bottom: 8px; }
.skin { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; padding: 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); color: inherit; text-align: left; font: inherit; cursor: pointer; }
.skin small { color: var(--sk-ink3); font-size: 12.5px; }
.skin[aria-pressed="true"] { border-color: var(--sk-accent); box-shadow: 0 0 0 2px var(--sk-accent); }
.swatch { display: flex; gap: 4px; margin-bottom: 8px; } .swatch i { width: 26px; height: 18px; border-radius: 3px; }
.swatch[data-skin-preview="strip"] i:nth-child(1) { background: #17302f; } .swatch[data-skin-preview="strip"] i:nth-child(2) { background: #fbe3b4; } .swatch[data-skin-preview="strip"] i:nth-child(3) { background: #cfe0ee; } .swatch[data-skin-preview="strip"] i:nth-child(4) { background: #0d6574; }
.swatch[data-skin-preview="partition"] i:nth-child(1) { background: #eceef5; border: 1px solid #d9dce8; } .swatch[data-skin-preview="partition"] i:nth-child(2) { background: #5a49a6; } .swatch[data-skin-preview="partition"] i:nth-child(3) { background: #a8456b; } .swatch[data-skin-preview="partition"] i:nth-child(4) { background: #2f7d6a; }
.tbl { width: 100%; border-collapse: collapse; font-size: 13.5px; }
.tbl th, .tbl td { padding: 11px 10px 11px 0; text-align: left; border-top: 1px solid var(--sk-line); vertical-align: top; }
.tbl thead th { border-top: 0; font: 600 11.5px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
</style>
