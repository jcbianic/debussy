// What waits for the Director, worded in the reader's language: the domain says a `kind` and facts (instance/attention.py), the console
// writes the sentences, once, for the Home and the Instance page. `why` is the one text that is not ours (another module wrote it): shown
// as it comes. Without Vue or Nuxt.
import type { Schemas } from "./gateway.gen";
import { hour, lasting, type Tongue } from "./format.ts";

export type Attention = Schemas["Attention"];
export type AttentionChange = Schemas["Change"];

/** The file an instance is defined in. */
const FILE = "debussy.toml";

/** A field of `debussy.toml` that differs, in a line: « version : 0.3.0 → 0.4.0 ». An extension's names say which are off, and that a
 * configuration moved (never its content). */
export function changeSaid(c: AttentionChange, { t }: Tongue): string {
  const names = (list: string | null, off: readonly string[]) => (list ?? "").split(", ").filter(Boolean).map((n) => (off.includes(n) ? `${n} (${t("shell.attention.off")})` : n)).join(", ");
  const running = c.field === "extensions" ? names(c.running, c.running_off ?? []) : c.running;
  const defined = c.field === "extensions" ? names(c.defined, c.defined_off ?? []) : c.defined;
  const moved = c.reconfigured && defined ? `${defined} (${t("shell.attention.reconfigured")})` : defined;
  return t("shell.attention.change", { field: c.field, running: running || "—", defined: moved || "—" });
}

/** When the closed quota starts again, in the reader's zone and as a span from now (« 16:00 », « dans 1 h 35 »): null when no end is known or it is past. */
export function quotaReopening(until: string, now: number, zone: string, tongue: Tongue): { at: string; in: string } | null {
  const left = (Date.parse(until) - now) / 1000;
  if (!(left > 0)) return null;
  const { t } = tongue;
  return { at: hour(until, zone), in: t("shell.attention.quota.in", { span: lasting(left, tongue) }) };
}

const servers = (a: Attention) => a.connectors.map((c) => c.server).join(", ");

/** The title and the detail of an attention ("" when it has none), from its kind and its facts. */
export function attentionWords(a: Attention, tongue: Tongue, zone: string, now: number): { title: string; detail: string } {
  const { t } = tongue;
  switch (a.kind) {
    case "no_taker": {
      const detail = t("shell.attention.no_taker.detail");
      return { title: t("shell.attention.no_taker.title"), detail: a.count ? `${detail} ${t("shell.attention.no_taker.detailAsked", { n: a.count })}` : detail };
    }
    case "ledger_mismatch": {
      const newer = a.ledger > a.reads;
      return {
        title: newer ? t("shell.attention.ledger_mismatch.newer", { ledger: a.ledger, reads: a.reads }) : t("shell.attention.ledger_mismatch.older", { ledger: a.ledger, reads: a.reads }),
        detail: newer ? t("shell.attention.ledger_mismatch.detail") : "",
      };
    }
    case "unreadable": return { title: t("shell.attention.unreadable.title", { file: FILE }), detail: a.why };
    case "not_restarted": {
      const kept = a.cycle === "update" ? t("shell.attention.not_restarted.keptUpdate") : t("shell.attention.not_restarted.keptRestart");
      return {
        title: a.cycle === "update" ? t("shell.attention.not_restarted.update") : t("shell.attention.not_restarted.restart"),
        detail: a.why ? t("shell.attention.not_restarted.withWhy", { why: a.why, kept }) : kept,
      };
    }
    case "session_failed": return {
      title: a.status === "failed" ? t("shell.attention.session_failed.failed", { name: a.session_name }) : t("shell.attention.session_failed.lost", { name: a.session_name }),
      detail: a.session_title,
    };
    case "quota": {
      const window = a.window === "five_hour" ? t("shell.attention.quota.fiveHour") : t("shell.attention.quota.sevenDay");
      const again = quotaReopening(a.until, now, zone, tongue);
      return {
        title: a.count ? t("shell.attention.quota.titleQueued", { window, n: a.count }) : t("shell.attention.quota.title", { window }),
        detail: !a.until ? t("shell.attention.quota.unknown")
          : again ? t("shell.attention.quota.reopens", { at: again.at, in: again.in })
          : t("shell.attention.quota.until", { at: hour(a.until, zone) }),
      };
    }
    case "paused": return { title: t("shell.attention.paused.title"), detail: t("shell.attention.paused.detail") };
    case "budget": return { title: t("shell.attention.budget.title"), detail: t("shell.attention.budget.detail") };
    case "pace": return { title: t("shell.attention.pace.title"), detail: a.why };
    case "budget_recomputed": return { title: t("shell.attention.budget_recomputed.title"), detail: t("shell.attention.budget_recomputed.detail") };
    case "queue_held": return { title: t("shell.attention.queue_held.title"), detail: a.why };
    case "no_product": return { title: t("shell.attention.no_product.title"), detail: t("shell.attention.no_product.detail", { file: FILE }) };
    case "behind": {
      const detail = t("shell.attention.behind.tagDetail", { n: a.count, running: a.running });
      return {
        title: t("shell.attention.behind.tag", { latest: a.latest }),
        detail: a.updatable ? detail : t("shell.attention.behind.notUpdatable", { detail }),
      };
    }
    case "repo_behind": return { title: t("shell.attention.repo_behind.title", { n: a.count }), detail: a.source };
    case "repo_ahead": return { title: t("shell.attention.repo_ahead.title", { n: a.count }), detail: "" };
    case "changed": return { title: t("shell.attention.changed.title"), detail: a.changes.map((c) => changeSaid(c, tongue)).join(" · ") };
    case "no_session": return { title: t("shell.attention.no_session.title"), detail: t("shell.attention.no_session.detail") };
    case "unfilled": return {
      title: t("shell.attention.unfilled.title", { n: a.count }),
      detail: a.unfilled.map((u) => t("shell.attention.unfilled.one", { agent: u.agent, posts: u.posts.join(", ") })).join(" · "),
    };
    case "template_changed": return {
      title: t("shell.attention.template_changed.title", { n: a.count, names: a.names.join(", ") }),
      detail: "",
    };
    case "mcp_failed": return { title: t("shell.attention.mcp_failed.title", { servers: servers(a) }), detail: "" };
    case "mcp_undeclared": return { title: t("shell.attention.mcp_undeclared.title", { servers: servers(a) }), detail: "" };
    case "mcp_undefined": return { title: t("shell.attention.mcp_undefined.title", { servers: servers(a), file: "mcp.toml" }), detail: a.why };
    case "mcp_unrestricted": return { title: t("shell.attention.mcp_unrestricted.title", { n: a.count }), detail: t("shell.attention.mcp_unrestricted.detail", { n: a.agents.length }) };
    case "miscast": return {
      title: a.names.length ? t("shell.attention.miscast.named", { names: a.names.join(", ") }) : t("shell.attention.miscast.title"),
      detail: a.why,
    };
  }
}
