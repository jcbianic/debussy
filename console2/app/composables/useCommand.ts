// Le bus de commandes : le cycle que chaque geste d'écriture répétait (envoi, attente, annulation différée, refus affichable, relecture).
// Deux choses publiques : `run(kind, payload, options)` et `state` (`busy` par clé, `error` = le dernier refus dit en français).
// Tout passe par `useGateway().send` (donc par le BFF, qui répond toujours par un reçu) ; aucune règle métier ici.
import { ref, type Ref } from "vue";
import type { CommandError, Receipt } from "@contract";
import { refusal } from "../utils/refusal.ts";

export type RunOptions = {
  // Le bouton occupé (défaut : `kind`). Avec `exclusive`, un second geste de même clé n'est pas envoyé : il rend un reçu « conflict ».
  key?: string;
  exclusive?: boolean;
  // Différé annulable : `announce` montre l'annonce avec son « Annuler » et rend de quoi la retirer ; rien n'est envoyé avant `delay` ms ;
  // annulé, `run` rend `undefined` (jamais un reçu : rien n'a été envoyé).
  delay?: number;
  announce?: (undo: () => void) => () => void;
  // Relu après le reçu, réussi ou non (un refus « l'état a changé » veut justement l'état à jour), avant de rendre la main.
  refresh?: () => unknown;
  // Mise à jour optimiste : appliquée tout de suite (synchrone, avant le moindre `await`), elle rend de quoi la retirer. Retirée dès le refus
  // (ou la panne), avec le reçu d'erreur ; sur un succès, retirée une fois la relecture faite, quand l'état réel a pris le relais (le reçu `ok`
  // permet de ne rien défaire de ce que la relecture a déjà dit). Un différé annulé la retire aussi (sans reçu). Retirée une seule fois.
  optimistic?: () => (receipt?: Receipt) => void;
};

export type CommandDeps = {
  send: (command: { kind: string } & Record<string, unknown>) => Promise<Receipt>;
  explain?: (e: CommandError) => string;
  busy?: Ref<Record<string, boolean>>;
  error?: Ref<string>;
};

export const BUSY_RECEIPT: Receipt = { ok: false, error: { code: "conflict", message: "geste déjà en cours" } };

export function createCommand(deps: CommandDeps) {
  const busy = deps.busy ?? ref<Record<string, boolean>>({});
  const error = deps.error ?? ref("");
  const explain = deps.explain ?? refusal;
  const mark = (key: string, on: boolean) => { busy.value = { ...busy.value, [key]: on }; };

  async function run(kind: string, payload: Record<string, unknown> = {}, options: RunOptions = {}): Promise<Receipt | undefined> {
    const key = options.key ?? kind;
    if (options.exclusive && busy.value[key]) return BUSY_RECEIPT;
    mark(key, true);
    error.value = "";
    let revert = options.optimistic?.();
    const undo = (receipt?: Receipt) => { const r = revert; revert = undefined; r?.(receipt); };
    try {
      if (options.delay !== undefined && !(await wait(options))) { undo(); return undefined; }
      let receipt: Receipt;
      try { receipt = await deps.send({ ...payload, kind }); }
      catch (e) { receipt = { ok: false, error: { code: "unavailable", message: (e as Error).message } }; }
      if (!receipt.ok) { error.value = explain(receipt.error); undo(receipt); }
      try { await options.refresh?.(); } finally { undo(receipt); }
      return receipt;
    } finally {
      undo();
      mark(key, false);
    }
  }

  // Vrai à l'échéance, faux si l'annonce a été annulée. Le minuteur de la console fait foi (le toast suspend le sien au survol).
  function wait(options: RunOptions): Promise<boolean> {
    return new Promise<boolean>((resolve) => {
      let dismiss = () => {};
      const timer = setTimeout(() => { dismiss(); resolve(true); }, options.delay);
      dismiss = options.announce?.(() => { clearTimeout(timer); dismiss(); resolve(false); }) ?? dismiss;
    });
  }

  return { run, state: { busy, error } };
}

// Un bus par portée : l'état (`busy`, `error`) est partagé entre tous les composants qui nomment la même portée.
export function useCommand(scope: string) {
  const gw = useGateway();
  return createCommand({
    send: (command) => gw.send(command as never),
    busy: useState<Record<string, boolean>>(`cmd-busy-${scope}`, () => ({})),
    error: useState<string>(`cmd-error-${scope}`, () => ""),
  });
}
