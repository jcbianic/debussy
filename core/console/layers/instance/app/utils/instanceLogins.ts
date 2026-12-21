import type { InstanceLogins } from "./instance";

export type LoginLine = InstanceLogins["logins"][number];

/** The link to hand the invited Director: the page's origin, `/welcome`, and the secret in the fragment (it never reaches a server's log). */
export function invitationLink(origin: string, secret: string): string {
  return `${origin.replace(/\/+$/, "")}/welcome#${secret}`;
}

/** The invited login the typed text names, else null: the form sends the Director to its row (« Nouveau lien »), a presentation of the list. */
export function invitedAlready(typed: string, logins: LoginLine[]): LoginLine | null {
  const login = typed.trim();
  return (login && logins.find((l) => l.login === login && l.state === "invited")) || null;
}

export function isLoopback(origin: string): boolean {
  const host = new URL(origin).hostname;
  return host === "localhost" || host === "[::1]" || /^127\./.test(host);
}
