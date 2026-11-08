// Le lot de réponses d'une carte orchestrée : les choix restent un brouillon local, un seul bouton les envoie ensemble.
import type { AnswerInput } from "@contract";

// Un brouillon de réponse à une question : une option, un texte, ou les deux.
export type AnswerDraft = { optionId?: string; text?: string };

// Le lot ne vaut que sur une carte orchestrée avec plusieurs questions ouvertes ; avec une seule, un clic envoie tout de suite.
export const batchMode = (orchestrated: boolean, openCount: number): boolean => orchestrated && openCount >= 2;

// Les réponses prêtes à partir : les questions encore ouvertes qui ont un brouillon, dans l'ordre de `openIds`, sans texte blanc.
export function pendingAnswers(draft: Record<string, AnswerDraft>, openIds: string[]): AnswerInput[] {
  const rows: AnswerInput[] = [];
  for (const question of openIds) {
    const d = draft[question];
    if (!d) continue;
    const text = d.text?.trim();
    if (!d.optionId && !text) continue;
    rows.push({ question, ...(d.optionId ? { optionId: d.optionId } : {}), ...(text ? { text } : {}) });
  }
  return rows;
}

export const sendLabel = (n: number): string => (n >= 2 ? `Envoyer les ${n} réponses` : "Envoyer la réponse");
