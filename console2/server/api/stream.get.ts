// Relaie le flux du seam vers le navigateur : un snapshot à l'ouverture, puis, à chaque révision, ce qui a changé (événement `delta`). Tous les onglets partagent un seul flux
// amont (`getHub`) : le snapshot n'est validé et sérialisé qu'une fois par révision, quel que soit leur nombre.
// Le flux dit la vérité sur le cœur : s'il est injoignable à l'ouverture, 502 ; s'il tombe en cours de route (flux amont rompu ou
// muet), le flux navigateur se ferme. Le navigateur sait alors qu'il est « en reconnexion » au lieu de croire à des données fraîches.
export default defineEventHandler(async (event) => {
  const hub = getHub();
  try {
    await hub.ready();
  } catch (error) {
    throw createError({ statusCode: 502, statusMessage: "Le cœur ne répond pas", message: (error as Error).message });
  }
  const stream = createEventStream(event);
  // Un battement régulier : un proxy ou le navigateur ne coupe pas un flux silencieux.
  const beat = setInterval(() => void stream.push({ event: "ping", data: "" }), 20_000);
  let ended = false;
  let leave = () => {};
  const end = async () => {
    if (ended) return;
    ended = true;
    clearInterval(beat);
    leave();
    await stream.close();
  };
  leave = hub.join({ send: (name, json) => void stream.push({ event: name, data: json }), down: () => void end() });
  stream.onClosed(end);
  return stream.send();
});
