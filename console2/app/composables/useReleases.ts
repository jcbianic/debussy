import { makeReleases, RELEASE_BASE_VERSION } from "~/data/releases";
import { dropPlanned, firstGate, gatesOf, isPlanned, movePlanned, scheduleOf, releaseVersions, waitingOf, type Release } from "~/utils/releases";
import { addIncident, addObjective, sayInGrill, publishTick, runCi } from "~/utils/releaseOps";

// Le magasin des releases. Le cœur ne sert pas encore les releases : la console les garde en local (démo) et ne les montre
// jamais sur un cœur qui ne les annonce pas (`features` ne nomme pas « releases »). Les gestes sont les fonctions de `utils/releaseOps`.
export function useReleases() {
  const gw = useGateway();
  const nowMs = useState("now", () => Date.now());
  const today = computed(() => new Date(nowMs.value));
  const releases = useState<Release[]>("releases", () => makeReleases(new Date(Date.now())));
  const available = computed(() => !gw.live.value || providesFeature(gw.snapshot.value, "releases"));
  const simulated = computed(() => !gw.live.value);

  const versions = computed(() => releaseVersions(releases.value, RELEASE_BASE_VERSION));
  const schedule = computed(() => scheduleOf(releases.value, today.value));
  const byId = (id: string) => releases.value.find((r) => r.id === id);
  const label = computed(() => today.value.toLocaleDateString("fr-FR", { day: "numeric", month: "short" }));
  const fmtDate = (d: Date) => d.toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
  const gates = (r: Release) => gatesOf(r.state);
  const waiting = (r: Release) => waitingOf(r.state);
  const totalWaiting = computed(() => releases.value.filter((r) => !r.merged).reduce((n, r) => n + waiting(r).length, 0));
  const next = () => releases.value.filter(isPlanned).map((r) => r.id);

  const move = (id: string, d: -1 | 1) => { releases.value = movePlanned(releases.value, id, d); };
  const drop = (dragId: string, overId: string) => { releases.value = dropPlanned(releases.value, dragId, overId); };
  const setType = (id: string, t: Release["type"]) => { const r = byId(id); if (r && !r.merged) r.type = t; };
  const setBudget = (id: string, k: "usd" | "days", v: number) => { const r = byId(id); if (r) r.budget[k] = Math.max(1, Math.round(v) || 1); };
  const uid = () => Math.random().toString(36).slice(2, 8);

  // Gestes à effet différé ou à identifiant : l'écran n'a pas à connaître les détails.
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

  const reset = () => { releases.value = makeReleases(new Date(Date.now())); };

  return { reset, releases, available, simulated, today, versions, schedule, byId, label, fmtDate, gates, waiting, totalWaiting, next, move, drop, setType, setBudget, firstGate, say, ci, publish, incident, objective, gw };
}
