import type { Tongue } from "./format.ts";

export function isNotFound(e: unknown): boolean {
  const err = e as { statusCode?: number; status?: number } | null;
  return (err?.statusCode ?? err?.status) === 404;
}

export function errorText(e: unknown, { t }: Tongue): string {
  const err = e as { data?: { detail?: unknown }; message?: string } | null;
  const d = err?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x: { msg?: string }) => x?.msg ?? "").filter(Boolean).join(", ") || t("shell.errors.invalid");
  return err?.message ?? t("shell.errors.generic");
}

export function errorCode(e: unknown): string {
  const code = (e as { data?: { code?: unknown } } | null)?.data?.code;
  return typeof code === "string" ? code : "";
}
