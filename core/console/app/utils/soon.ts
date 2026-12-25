// What a page waits for, but for a moment only: a read outside the ledger (a file, a session's stream, `git`, a repository on the network) may take seconds, and no page waits seconds for one.

/** How long. Such a read takes 2 to 25 ms where all is at hand, and a page that waits this long for one that does not is still there in less than 200. */
const SOON_MS = 80;

/** `answer`, or nothing once it is late: as the server waits for it that draws a page (`hurried`). The browser, which reads what the server did not wait for as soon as the page
 *  is there, waits for it. */
export function soon<T>(answer: Promise<T>, hurried: boolean = import.meta.server, ms = SOON_MS): Promise<T | undefined> {
  if (!hurried) return answer;
  return new Promise((said, failed) => {
    const late = setTimeout(() => said(undefined), ms);
    answer.then(said, failed).finally(() => clearTimeout(late));
  });
}
