// Before every route: what the console answers a browser that is not at the hub travels compressed (`server/utils/zip.ts`, ADR 0107 D7).
// A call the console makes to itself (its server rendering) has no peer on a socket, and a browser at the hub gains nothing: both pass.
import { atHub } from "../utils/hub";
import { compressAnswer, encodingOf } from "../utils/zip";

export default defineEventHandler((event) => {
  const { req, res } = event.node;
  const socket = req.socket;
  if (!socket?.remoteAddress || req.method === "HEAD" || atHub(socket.remoteAddress, socket.localAddress)) return;
  const encoding = encodingOf(getRequestHeader(event, "accept-encoding"));
  if (encoding) compressAnswer(res, encoding);
});
