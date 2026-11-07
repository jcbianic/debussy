// Ce qu'une erreur de `$fetch` (ofetch) dit : son statut HTTP et son message (celui du BFF d'abord). Pur, partagé par tous les composables.
export const httpStatus = (e: unknown): number | undefined => {
  if (typeof e !== "object" || e === null) return undefined;
  if ("statusCode" in e && typeof e.statusCode === "number") return e.statusCode;
  return "status" in e && typeof e.status === "number" ? e.status : undefined;
};

export const httpMessage = (e: unknown): string => {
  const x = e as { data?: { message?: string }; statusMessage?: string; message?: string };
  return x.data?.message ?? x.statusMessage ?? x.message ?? String(e);
};
