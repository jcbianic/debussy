import { GO_DELAY_MS, goGuard, secondsLeft } from "~/utils/homeGo";
import { refusal } from "~/utils/refusal";

// Le Go annulable de l'Accueil : un Go retenu 5 s, annulable, puis envoyé comme un verdict `validate`. Un seul à la fois.
// L'état est partagé (`useState`) ; les minuteurs vivent au niveau du module, côté client : ils survivent à la page, et le toast reste annulable de partout.
// Le minuteur de la console fait foi (le toast Nuxt UI suspend le sien au survol : `duration: 0`). Si l'onglet se ferme, rien ne part.
type Armed = { task: string; version?: number; startedAt: number; sending: boolean };
let sendTimer: ReturnType<typeof setTimeout> | undefined;
let tickTimer: ReturnType<typeof setInterval> | undefined;

const toastId = (task: string) => `go-${task}`;
const stop = () => { clearTimeout(sendTimer); clearInterval(tickTimer); sendTimer = tickTimer = undefined; };

export function useDeferredGo() {
  const { cards, verdict } = useConsole();
  const toast = useToast();
  const pending = useState<Armed | null>("deferred-go", () => null);
  const now = useState("deferred-go-now", () => Date.now());
  // Secondes restantes ; 0 pendant l'envoi.
  const left = computed(() => (pending.value && !pending.value.sending ? secondsLeft(pending.value.startedAt, now.value) : pending.value ? 0 : undefined));
  const countdown = (n: number) => `Envoi dans ${n} s`;

  function cancel() {
    const p = pending.value;
    if (!p || p.sending) return;
    stop();
    pending.value = null;
    toast.remove(toastId(p.task));
    toast.add({ title: "Go annulé", description: p.task, icon: "i-lucide-undo-2", color: "neutral", duration: 2500 });
  }

  async function send(p: Armed) {
    pending.value = { ...p, sending: true };
    toast.remove(toastId(p.task));
    const verdictNow = cards.value.find((c) => c.task === p.task);
    const guard = goGuard(p, verdictNow);
    if (guard !== "send") {
      pending.value = null;
      toast.add({ title: "Go non envoyé", description: guard === "changed" ? `${p.task} a un nouveau cadrage : relis-le avant de trancher.` : `${p.task} n'attend plus ton verdict.`, icon: "i-lucide-triangle-alert", color: "warning" });
      return;
    }
    const receipt = await verdict(p.task, "validate");
    pending.value = null;
    if (!receipt.ok) { toast.add({ title: "Go refusé", description: `${p.task} : ${refusal(receipt.error)}`, icon: "i-lucide-circle-alert", color: "error" }); return; }
    toast.add({ title: "Go donné", description: p.task, icon: "i-lucide-check", color: "success" });
  }

  function go(task: string, version?: number) {
    if (import.meta.server || pending.value) return;
    const p: Armed = { task, ...(version === undefined ? {} : { version }), startedAt: Date.now(), sending: false };
    pending.value = p;
    now.value = p.startedAt;
    toast.add({ id: toastId(task), title: `Go sur ${task}`, description: countdown(secondsLeft(p.startedAt, now.value)), icon: "i-lucide-timer", color: "neutral", duration: 0, progress: false, close: false, actions: [{ label: "Annuler", color: "neutral", variant: "outline", onClick: cancel }] });
    tickTimer = setInterval(() => {
      now.value = Date.now();
      const n = secondsLeft(p.startedAt, now.value);
      if (n > 0) toast.update(toastId(task), { description: countdown(n), duration: 0 });
    }, 1000);
    sendTimer = setTimeout(() => { stop(); void send(p); }, GO_DELAY_MS);
  }

  return { pending, left, go, cancel };
}
