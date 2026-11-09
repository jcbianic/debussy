// What the console knows of the gateway in general, whatever the brick: the shape of its errors. Tested by `pnpm test`.

/** The readable message of a gateway error (`detail`, a string or FastAPI's validation list). */
export function errorText(e: unknown): string {
  const err = e as { data?: { detail?: unknown }; message?: string } | null;
  const d = err?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x: { msg?: string }) => x?.msg ?? "").filter(Boolean).join(", ") || "requête invalide";
  return err?.message ?? "erreur";
}
