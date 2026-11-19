// What the console knows of the gateway in general, whatever the brick: the shape of its errors. Tested by `pnpm test`.
import { FRENCH, type Tongue } from "./format.ts";

/** True when a read failed because what it asks for does not exist (the gateway's 404): asking again will not change the answer. A gateway
 *  that is down is not one: that read is worth asking again. */
export function isNotFound(e: unknown): boolean {
  const err = e as { statusCode?: number; status?: number } | null;
  return (err?.statusCode ?? err?.status) === 404;
}

/** The readable message of a gateway error (`detail`, a string or FastAPI's validation list). */
export function errorText(e: unknown, { t }: Tongue = FRENCH): string {
  const err = e as { data?: { detail?: unknown }; message?: string } | null;
  const d = err?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x: { msg?: string }) => x?.msg ?? "").filter(Boolean).join(", ") || t("shell.errors.invalid");
  return err?.message ?? t("shell.errors.generic");
}
