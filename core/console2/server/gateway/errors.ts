// Les deux manières dont le cœur ne donne pas de réponse, dites une seule fois pour tout le BFF (relay.ts, artifact.ts, http-gateway.ts).
// Le cœur répond 404 sur une route qu'il ne sert pas (cœur plus ancien que la tranche 5) : ce n'est pas une panne.
// `status` : 404 (route absente) ou 501 (le cœur la refuse) ; c'est celui que le BFF répond, avec ce message.
export class Unsupported extends Error {
  status: 404 | 501;
  constructor(message: string, status: 404 | 501 = 404) { super(message); this.status = status; }
}

// 404, 405 ou 501 : le cœur ne sert pas cette route (ce n'est pas une panne).
export const routeMissing = (status: number): boolean => status === 404 || status === 405 || status === 501;


// Le cœur ne répond pas : 502, avec la cause réseau si on la connaît.
export function unreachable(error: unknown): { status: 502; message: string } {
  const e = error as Error & { cause?: { code?: string } };
  return { status: 502, message: `Le cœur ne répond pas : ${e.message}${e.cause?.code ? ` (${e.cause.code})` : ""}` };
}
