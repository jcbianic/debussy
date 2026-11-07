// HTTPS de la console v2 : une seule règle, la même que Nitro (nitro.mjs : certificat ET clé). Un certificat sans clé n'est pas du TLS :
// Nitro sert alors en clair, donc le cookie ne doit pas être Secure et l'Origin attendue est http. bin/console2 pose les deux variables ou aucune.
export function tlsOn(env: Record<string, string | undefined> = process.env): boolean {
  return !!(env.NITRO_SSL_CERT && env.NITRO_SSL_KEY);
}
