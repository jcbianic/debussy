// Ce que la console sait de la passerelle en général, quelle que soit la brique : la forme de ses erreurs. Testé par `pnpm test`.

/** Le message lisible d'une erreur de la passerelle (`detail`, une chaîne ou la liste de validation de FastAPI). */
export function errorText(e: unknown): string {
  const err = e as { data?: { detail?: unknown }; message?: string } | null;
  const d = err?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x: { msg?: string }) => x?.msg ?? "").filter(Boolean).join(", ") || "requête invalide";
  return err?.message ?? "erreur";
}
