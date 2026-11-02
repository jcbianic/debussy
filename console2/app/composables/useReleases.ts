import { makeReleases, RELEASE_BASE_VERSION } from "~/data/releases";
import { dropPlanned, firstGate, gatesFor, isPlanned, movePlanned, releaseVersions, scheduleOf, waitingFor, type Release } from "~/utils/releases";
import { addIncident, addObjective, sayInGrill, publishTick, runCi } from "~/utils/releaseOps";
import { detailToState, rowToRelease } from "~/utils/releaseLive";
import { droppedIds, movedIds } from "~/utils/releasePlan";
import { refusal } from "~/utils/refusal";
import type { Receipt } from "@contract";
import type { ReleaseCommand, ReleaseCommandKind, ReleaseDetailView, ReleasesView } from "../../contract-guildery/releases";

const POLL_MS = 20_000;
// Les releases lues au cœur, gardées d'un rafraîchissement à l'autre : tant qu'une release n'a pas changé, c'est le même objet, et l'état
// d'affichage de ses écrans (question et constat courants) ne revient pas à zéro. Côté client seulement : rien n'est lu au cœur côté serveur.
const memo = new Map<string, { sig: string; release: Release }>();

// Le magasin des releases. Branchée à un cœur qui les annonce (`features` nomme « releases »), la console les lit (lecture seule) ; sans cœur,
// elle montre sa démo ; sur un cœur qui ne les annonce pas, elle le dit. Les gestes locaux sont les fonctions de `utils/releaseOps` (démo).
export function useReleases() {
  const gw = useGateway();
  const nowMs = useState("now", () => Date.now());
  const today = computed(() => new Date(nowMs.value));
  const demo = useState<Release[]>("releases", () => makeReleases(new Date(Date.now())));
  const list = useState<ReleasesView | null>("releases-live", () => null);
  const details = useState<Record<string, ReleaseDetailView>>("releases-details", () => ({}));
  const error = useState("releases-error", () => "");
  const detailError = useState<Record<string, string>>("releases-detail-error", () => ({}));

  const rev = computed(() => list.value?.rev ?? "");
  const production = computed(() => (live.value ? list.value?.production ?? [] : []));   // une ligne par contexte de production
  const live = computed(() => gw.live.value && providesFeature(gw.snapshot.value, "releases"));
  const available = computed(() => !gw.live.value || live.value);
  const simulated = computed(() => !gw.live.value);

  const releases = computed<Release[]>(() => {
    if (!live.value) return demo.value;
    const view = list.value;
    if (!view) return [];
    const at = new Date(view.at);
    return view.releases.map((row) => {
      const d = details.value[row.id];
      const sig = `${JSON.stringify(row)}|${d?.rev ?? ""}`;
      const hit = memo.get(row.id);
      if (hit?.sig === sig) return hit.release;
      const r = rowToRelease(row, at);
      r.live!.unavailable = d?.unavailable ?? view.unavailable;
      if (d) {
        r.state = detailToState(d);
        r.live!.detail = d;
        if (hit) { const was = toRaw(hit.release).state; r.state.grillAt = was.grillAt; r.state.findingAt = was.findingAt; }   // lu brut : le curseur n'est pas une dépendance de la liste
      }
      // Réactive : les curseurs que les écrans y écrivent (Grill, Review, Head) redessinent l'écran, comme en démo (un useState).
      const rr = reactive(r) as Release;
      memo.set(row.id, { sig, release: rr });
      return rr;
    });
  });

  // Ce que la passerelle sert en écriture (`ReleasesView.commands`) : en démo, les gestes sont locaux ; en direct, un bouton n'existe que si son kind est annoncé.
  const canRelease = (kind: ReleaseCommandKind) => live.value && (list.value?.commands ?? []).includes(kind);
  const versions = computed(() => releaseVersions(releases.value, RELEASE_BASE_VERSION));
  const schedule = computed(() => scheduleOf(releases.value, today.value));
  const byId = (id: string) => releases.value.find((r) => r.id === id);
  const label = computed(() => today.value.toLocaleDateString("fr-FR", { day: "numeric", month: "short" }));
  const fmtDate = (d: Date) => d.toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
  const gates = (r: Release) => gatesFor(r);
  const waiting = (r: Release) => waitingFor(r);
  const totalWaiting = computed(() => releases.value.filter((r) => !r.merged).reduce((n, r) => n + waiting(r).length, 0));
  const next = () => releases.value.filter(isPlanned).map((r) => r.id);

  // Lecture au cœur. Le détail d'une release se relit avec la liste (même cadence) tant que l'écran est ouvert.
  async function refresh() {
    if (!live.value) return;
    try { list.value = await $fetch<ReleasesView>("/api/releases"); error.value = ""; }
    catch (e) { error.value = (e as { statusMessage?: string; message?: string }).statusMessage ?? (e as Error).message; }
  }
  async function loadDetail(id: string) {
    if (!live.value) return;
    try { details.value = { ...details.value, [id]: await $fetch<ReleaseDetailView>(`/api/release/${encodeURIComponent(id)}`) }; detailError.value = { ...detailError.value, [id]: "" }; }
    catch (e) { detailError.value = { ...detailError.value, [id]: (e as { statusMessage?: string; message?: string }).statusMessage ?? (e as Error).message }; }
  }

  // Une commande de release au cœur (le BFF répond toujours par un reçu) ; la liste est relue ensuite, que la commande ait réussi ou non
  // (un refus « la file a changé » veut justement la file à jour).
  const planError = useState("releases-plan-error", () => "");
  const planBusy = useState("releases-plan-busy", () => false);
  async function sendRelease(command: ReleaseCommand): Promise<Receipt> {
    planBusy.value = true;
    try {
      const receipt = (await $fetch<Receipt>("/api/command", { method: "POST", body: command, headers: { "X-Guildery": "1" }, ignoreResponseError: true })) as Receipt;
      planError.value = receipt.ok ? "" : `${L.releases.live.orderFailed} · ${refusal(receipt.error)}`;
      await refresh();
      return receipt;
    } catch (e) {
      planError.value = `${L.releases.live.orderFailed} · ${(e as Error).message}`;
      return { ok: false, error: { code: "unavailable", message: (e as Error).message } };
    } finally { planBusy.value = false; }
  }
  const planAdd = (command: Extract<ReleaseCommand, { kind: "release-plan-add" }>) => sendRelease(command);
  // « Nouvelle release » : sa propre pastille de travail et son propre message (un lancement dure quelques secondes : branche et milestone sur GitHub).
  const launchBusy = useState("releases-launch-busy", () => false);
  const launchMessage = useState("releases-launch-message", () => "");
  async function launchRelease(command: Extract<ReleaseCommand, { kind: "release-new" }>): Promise<Receipt> {
    if (launchBusy.value) return { ok: false, error: { code: "conflict", message: L.releases.live.newRelease.sending } };
    launchBusy.value = true;
    launchMessage.value = "";
    try {
      const receipt = (await $fetch<Receipt>("/api/command", { method: "POST", body: command, headers: { "X-Guildery": "1" }, ignoreResponseError: true })) as Receipt;
      launchMessage.value = receipt.ok ? L.releases.live.newRelease.done(command.version) : `${L.releases.live.newRelease.failed} · ${refusal(receipt.error)}`;
      await refresh();
      return receipt;
    } catch (e) {
      launchMessage.value = `${L.releases.live.newRelease.failed} · ${(e as Error).message}`;
      return { ok: false, error: { code: "unavailable", message: (e as Error).message } };
    } finally { launchBusy.value = false; }
  }
  const ordering = computed(() => live.value && canRelease("release-plan-order"));
  const order = (ids: string[] | null) => { if (ids && !planBusy.value) void sendRelease({ kind: "release-plan-order", ids }); };

  // Réordonner : en direct, la file complète part à la passerelle ; en démo, c'est local. Type, budget et gestes de la démo : démo seulement.
  const move = (id: string, d: -1 | 1) => { if (live.value) order(movedIds(next(), id, d)); else demo.value = movePlanned(demo.value, id, d); };
  const drop = (dragId: string, overId: string) => { if (live.value) order(droppedIds(next(), dragId, overId)); else demo.value = dropPlanned(demo.value, dragId, overId); };
  const setType = (id: string, t: Release["type"]) => { const r = demo.value.find((x) => x.id === id); if (r && !r.merged) r.type = t; };
  const setBudget = (id: string, k: "usd" | "days", v: number) => { const r = demo.value.find((x) => x.id === id); if (r) r.budget[k] = Math.max(1, Math.round(v) || 1); };
  const uid = () => Math.random().toString(36).slice(2, 8);
  const say = (r: Release, qid: string, text: string, done?: () => void) => {
    const q = r.state.grill.find((x) => x.id === qid); if (!q) return;
    const nx = sayInGrill(q, text);
    setTimeout(() => { q.thread.push({ text: nx.reply, ...(nx.option ? { option: nx.option } : {}) }); done?.(); }, 450);
  };
  const ci = (r: Release) => runCi(r.state, label.value);
  const publish = (r: Release) => {
    const step = (i: number) => { if (publishTick(r.state, i)) setTimeout(() => step(i + 1), 700); };
    step(0);
  };
  const incident = (r: Release, title: string) => addIncident(r.state, title, label.value, `i${uid()}`);
  const objective = (r: Release, name: string) => addObjective(r.state, name, `o${uid()}`);
  const reset = () => { demo.value = makeReleases(new Date(Date.now())); };

  // Interrogation périodique, pour la page qui l'utilise : à appeler au montage, l'arrêt est rendu.
  function poll(id?: string): () => void {
    const tick = () => { refresh().then(() => { if (id) loadDetail(id); }); };
    tick();
    const t = setInterval(tick, POLL_MS);
    const stop = watch(live, (v) => { if (v) tick(); });
    return () => { clearInterval(t); stop(); };
  }

  return { reset, rev, production, canRelease, ordering, planAdd, launchRelease, launchBusy, launchMessage, planError, planBusy, releases, live, available, simulated, today, versions, schedule, byId, label, fmtDate, gates, waiting, totalWaiting, next, move, drop, setType, setBudget, firstGate,
    say, ci, publish, incident, objective, gw, error, detailError, refresh, loadDetail, poll };
}
