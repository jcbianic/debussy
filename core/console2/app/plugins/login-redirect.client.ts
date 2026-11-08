// Session perdue (mot de passe changé, cookie expiré) : l'API répond 401 « login required » ; on recharge la page, qui renvoie au login (comme la v1).
export default defineNuxtPlugin(() => {
  globalThis.$fetch = $fetch.create({
    onResponseError({ response }) {
      if (response.status === 401) location.reload();
    },
  }) as typeof $fetch;
});
