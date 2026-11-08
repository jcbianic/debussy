import { test, expect, type Locator, type Page } from '@playwright/test';
import path from 'node:path';
import { setupScenario, extendScenario, type RouteOverride, type Scenario } from './helpers/scenario';
import { capturePage, hideToasts, waitForAppReady } from './helpers/capture';
import * as f from '../ui-integration/audit/mock-factories';
import { established, newUser, shortStoryCollection, recueilPiece, recueilStoryList } from './scenarios';

/**
 * The first-project flow: two equal entries (import / blank page), the import
 * dialog (Manuscript, Confirm, locked progress), the blank-page dialog, the
 * type choice in every state, the arrival recap on the collection page, and
 * the surfaces that continue from there (empty collection, home, list chips,
 * session picker). Desktop (1280) and mobile (390), light and dark.
 *
 * No backend: `yarn screens:mock first-project-flow`.
 */

const NEW_ID = 7;
const EXISTING_ID = 5;
const TITLE = 'Les Heures Bleues';
const FIXTURES = path.resolve(process.cwd(), 'tests/e2e-live/fixtures/multi-import');

const VIEWPORTS = [
  { tag: 'desktop', width: 1280, height: 800 },
  { tag: 'mobile', width: 390, height: 844 },
] as const;

// ---------------------------------------------------------------------------
// Data
// ---------------------------------------------------------------------------

const WORDS = ['mer', 'quai', 'sel', 'phare', 'brume', 'voile', 'marée', 'lanterne', 'écume', 'vent', 'port', 'nuit'];

function prose(count: number): string {
  return Array.from({ length: count }, (_, i) => WORDS[i % WORDS.length]).join(' ');
}

interface ChapterSpec {
  title: string;
  words: number;
}

/** A `POST /import/analyze` body whose chapters measure exactly `words` words on the client. */
function analysisOf(filename: string, chapters: ChapterSpec[], strategy = 'headings') {
  const paragraphs: string[] = [];
  const previews = chapters.map((chapter, index) => {
    const start = paragraphs.length;
    if (index === 0) paragraphs.push(`# ${TITLE}`);
    const remaining = chapter.words - (index === 0 ? 3 : 0);
    const chunk = Math.ceil(remaining / 3);
    for (let left = remaining; left > 0; left -= chunk) paragraphs.push(prose(Math.min(chunk, left)));
    const end = paragraphs.length;
    return {
      index,
      title: chapter.title,
      wordCount: chapter.words,
      paragraphCount: end - start,
      preview: prose(12) + '…',
      startIndex: start,
      contentStartIndex: start,
      contentEndIndex: end,
    };
  });
  return {
    filename,
    strategy,
    chapterCount: chapters.length,
    totalWordCount: chapters.reduce((sum, c) => sum + c.words, 0),
    totalParagraphs: paragraphs.length,
    chapters: previews,
    paragraphs,
  };
}

const TWELVE: ChapterSpec[] = [
  ['Le quai', 3200], ['La lanterne', 4100], ['Le frère', 5200], ['Un mot', 180],
  ['La tempête', 4800], ['Le retour', 5600], ['Tout le reste', 12400], ['La veille', 3900],
  ['Le pilote', 6100], ['Les cartes', 2900], ['Épigraphe', 90], ['La marée haute', 5000],
].map(([title, words]) => ({ title: title as string, words: words as number }));

const THREE: ChapterSpec[] = [
  { title: 'Chapitre un', words: 3200 },
  { title: 'Chapitre deux', words: 4100 },
  { title: 'Chapitre trois', words: 5200 },
];

const TOO_SHORT: ChapterSpec[] = [
  { title: 'Prologue', words: 120 },
  { title: 'Un matin', words: 180 },
  { title: 'Un soir', words: 90 },
];

function importBody(chapters: ChapterSpec[], projectId = NEW_ID, firstId = 101) {
  const listed = chapters.map((c, i) => ({ storyId: firstId + i, title: c.title, wordCount: c.words }));
  return {
    projectId,
    importId: `imp_${projectId}`,
    chaptersCreated: listed.length,
    paragraphsCreated: listed.length * 3,
    storyIds: listed.map((c) => c.storyId),
    firstStoryId: listed[0]?.storyId ?? null,
    chapters: listed,
    totalWordCount: listed.reduce((sum, c) => sum + c.wordCount, 0),
  };
}

const PROJECT_DEFAULTS = {
  name: TITLE, description: '', type: 'novel', nodesCount: 0, sessionsCount: 0, progressRatio: 0,
  createdAt: '2026-10-21T08:00:00Z', updatedAt: '2026-10-21T08:00:00Z', lastActivityAt: '2026-10-21T08:00:00Z',
  trainingRunId: null, resumeNodeId: null, lastNodeTitle: null, dailyPractice: false, journalPromptsEnabled: false,
  activePromptCollections: [], searchEnabled: true, recentEntriesEnabled: true, onThisDayEnabled: true,
  isOwner: true, authoredByOwner: true, pendingImport: false,
};

const project = (id: number, over: Record<string, unknown> = {}) =>
  f.createMockProject(id, { ...PROJECT_DEFAULTS, ...over });

const listBody = (items: unknown[]) => ({ items, totalCount: items.length, limit: 20, offset: 0 });

function pieces(chapters: ChapterSpec[], firstId = 101) {
  return chapters.map((c, i) => recueilPiece(firstId + i, c.title, 'planned', c.words, 0));
}

// ---------------------------------------------------------------------------
// Scenarios
// ---------------------------------------------------------------------------

const QUEUED_TASK = {
  id: 91,
  kind: 'prima_lectio_review',
  instruction: 'Relire « Le quai ».',
  status: 'pending',
  projectId: NEW_ID,
  nodeId: 101,
  nodeTitle: 'Le quai',
  projectName: TITLE,
  resultSummary: null,
  resultUrl: null,
  createdAt: '2026-10-21T08:05:00Z',
  updatedAt: '2026-10-21T08:05:00Z',
  completedAt: null,
};

const CONNECTED: RouteOverride = {
  match: 'oauth/connections',
  body: {
    connections: [{
      clientId: 'claude-code',
      clientName: 'Claude',
      scopes: ['coach:read', 'coach:write'],
      grantedAt: '2026-01-01T00:00:00Z',
      lastUsedAt: '2026-10-20T00:00:00Z',
    }],
  },
};

/** The collection page's rail cards answer with zeros, not the shared fixture's two hours of writing. */
const QUIET_COLLECTION: RouteOverride[] = [
  {
    match: /^projects\/\d+\/stats$/,
    body: { projectId: NEW_ID, totalWritingSeconds: 0, totalSessions: 0, totalWordsWritten: 0 },
  },
  ...(shortStoryCollection.overrides ?? []).filter((o) => o.match !== 'documents/projects'),
];

interface WorldOptions {
  chapters?: ChapterSpec[];
  analysis?: ReturnType<typeof analysisOf>;
  type?: string;
  /** The project as the server returns it once created (and on every later read). */
  landed?: Record<string, unknown>;
  stories?: ChapterSpec[];
  existing?: unknown[];
  extra?: RouteOverride[];
}

/** A new account whose creation and import succeed, landing on project 7. */
function world(name: string, options: WorldOptions = {}): Scenario {
  const chapters = options.chapters ?? THREE;
  const landed = options.landed ?? project(NEW_ID, { type: options.type ?? 'novel', nodesCount: chapters.length });
  return extendScenario(newUser, {
    name,
    description: `first-project flow: ${name}`,
    overrides: [
      ...(options.extra ?? []),
      { match: 'projects', method: 'GET', body: listBody(options.existing ?? []) },
      { match: 'projects', method: 'POST', body: landed },
      { match: `projects/${NEW_ID}`, method: 'GET', body: landed },
      { match: `projects/${NEW_ID}/stories`, body: recueilStoryList(pieces(options.stories ?? chapters)) },
      { match: 'import/analyze', method: 'POST', body: options.analysis ?? analysisOf('les-heures-bleues.md', chapters) },
      { match: 'import/chapters', method: 'POST', body: importBody(chapters) },
      { match: 'import/files', method: 'POST', body: importBody(chapters) },
      ...QUIET_COLLECTION,
    ],
  });
}

/** An account with project 5 (three chapters) importing three more into it. */
function intoWorld(name: string, { importDelayMs }: { importDelayMs?: number } = {}): Scenario {
  const existing = project(EXISTING_ID, { nodesCount: 3 });
  const grown = { ...existing, nodesCount: 6 };
  return world(name, {
    chapters: THREE,
    existing: [existing],
    extra: [
      { match: `projects/${EXISTING_ID}`, method: 'GET', body: grown },
      { match: `projects/${EXISTING_ID}/stories`, body: recueilStoryList(pieces([...THREE, ...THREE])) },
      {
        match: 'import/chapters',
        method: 'POST',
        body: importBody(THREE, EXISTING_ID, 201),
        ...(importDelayMs ? { delayMs: importDelayMs } : {}),
      },
    ],
  });
}

const NO_SESSIONS = { items: [], total: 0, page: 1, totalPages: 0, limit: 10, offset: 0 };

/** A writer with history and the given projects. */
function accountWith(name: string, projects: unknown[], extra: RouteOverride[] = []): Scenario {
  return extendScenario(established, {
    name,
    description: `established account: ${name}`,
    overrides: [
      ...extra,
      { match: 'projects', method: 'GET', body: listBody(projects) },
      { match: 'auth/me/preferences', body: { ...f.createMockUserPreferences(), projectsView: 'list' } },
      { match: 'sessions', body: NO_SESSIONS },
      ...QUIET_COLLECTION,
    ],
  });
}

function onboardingFirstStep(): Scenario {
  const step = {
    id: 'project',
    nameKey: 'onboarding.steps.project.title',
    descriptionKey: 'onboarding.steps.project.description',
    isCompleted: false,
    isLocked: false,
    action: 'open-project-modal',
    route: null,
    orGroup: null,
    isGroupCompleted: false,
  };
  return extendScenario(world('onboarding'), {
    name: 'onboarding-first-project',
    description: 'Level 1 with the first-project step open',
    overrides: [
      {
        match: 'gamification/levels/current',
        body: {
          level: f.createMockLevelDefinition(1),
          steps: [step],
          completionPercentage: 0,
          isComplete: false,
          isLastLevel: false,
          allLevelsCompleted: false,
        },
      },
      {
        match: 'gamification/onboarding/data',
        body: {
          levels: [{
            levelNumber: 1,
            nameKey: 'gamification.levels.gettingStarted.name',
            steps: [{ ...step, displayOrder: 1, badge: null }],
          }],
          earnedBadgeIds: [],
        },
      },
    ],
  });
}

// ---------------------------------------------------------------------------
// Page helpers
// ---------------------------------------------------------------------------

// A dev-only live-editing overlay (impeccable) injects a toolbar into every capture.
async function blockDevOverlay(page: Page) {
  await page.route('**://localhost:8400/**', (route) => route.abort());
}

async function shot(page: Page, name: string) {
  await capturePage(page, `${name}-light`, 'light');
  await capturePage(page, `${name}-dark`, 'dark');
}

async function open(page: Page, url: string) {
  await page.goto(url, { timeout: 180_000, waitUntil: 'domcontentloaded' });
  await waitForAppReady(page);
  await expect(page.getByRole('banner').or(page.locator('main')).first()).toBeVisible({ timeout: 60_000 });
  await hideToasts(page);
  await page.waitForTimeout(1500);
}

/** Replaces the scenario answering the API, keeping the page (a fresh state in the same test). */
async function stage(page: Page, scenario: Scenario) {
  await page.unroute('**/api/v1/**').catch(() => undefined);
  await blockDevOverlay(page);
  await setupScenario(page, scenario);
}

const dialog = (page: Page) => page.getByRole('dialog').filter({ visible: true }).first();
const byId = (scope: Page | Locator, id: string) => scope.locator(`[data-testid="${id}"]`);
const settle = (page: Page, ms = 700) => page.waitForTimeout(ms);

/** Opens /app/projects, clicks the entries in order, and waits for `readyTestId` inside the dialog. */
async function openDialog(page: Page, entryTestIds: string[], readyTestId: string): Promise<Locator> {
  await open(page, '/app/projects');
  for (const id of entryTestIds) await byId(page, id).click();
  const d = dialog(page);
  await expect(byId(d, readyTestId)).toBeVisible({ timeout: 30_000 });
  await settle(page, 900);
  return d;
}

const MANUSCRIPT_STEP = 'manuscript-step';
const openImportFromEmpty = (page: Page) => openDialog(page, ['choice-import'], MANUSCRIPT_STEP);
const openBlankFromEmpty = (page: Page) => openDialog(page, ['choice-blank'], 'blank-modal');
/** The header entry of an account that already has projects (a chooser sheet on mobile). */
const openImportFromHeader = (page: Page, mobile: boolean) =>
  openDialog(page, mobile ? ['projects-masthead-new', 'choice-import'] : ['projects-masthead-import'], MANUSCRIPT_STEP);

async function pickSingle(page: Page, name = 'les-heures-bleues.md') {
  await page.setInputFiles('[data-testid="file-input"]', {
    name,
    mimeType: 'text/markdown',
    buffer: Buffer.from('# Les Heures Bleues\n\nmot mot mot'),
  });
}

async function pickMulti(page: Page) {
  await page.setInputFiles(
    '[data-testid="file-input"]',
    ['calypso.md', 'ithaque.md', 'nausicaa.md'].map((name) => path.join(FIXTURES, name)),
  );
}

async function waitForReview(d: Locator) {
  await expect(byId(d, 'chapter-review').locator('li').first()).toBeVisible({ timeout: 20_000 });
}

async function toConfirm(page: Page, d: Locator) {
  await byId(d, 'footer-primary').click();
  await expect(byId(d, 'confirm-step')).toBeVisible({ timeout: 15_000 });
  await settle(page, 900);
}

async function chooseAxis(d: Locator, axis: 'story' | 'ideas' | 'journal') {
  await d.locator(`label:has([data-testid="axis-${axis}"])`).click();
}

const chooseCard = (d: Locator, type: string) => byId(d, `type-card-${type}`).click();

/** Brings the foot of the type choice into view without scrolling past it. */
async function showTypeChoice(page: Page, d: Locator) {
  await byId(d, 'type-permanence').scrollIntoViewIfNeeded();
  await settle(page, 500);
}

type Tweak = (page: Page) => Promise<void>;

/** Empty account, import dialog open, file picked and split reviewed. `tweak` runs after the scenario is installed so its routes win. */
async function importedWork(page: Page, scenario: Scenario, tweak?: Tweak): Promise<Locator> {
  await stage(page, scenario);
  await tweak?.(page);
  const d = await openImportFromEmpty(page);
  await pickSingle(page);
  await waitForReview(d);
  await settle(page, 600);
  return d;
}

/** From the confirm step: choose the story axis and start the creation. */
async function submitStory(page: Page, d: Locator) {
  await toConfirm(page, d);
  await chooseAxis(d, 'story');
  await byId(d, 'footer-primary').click();
}

/** Header import into project 5 (duplicate title), up to the confirm step. */
async function confirmIntoExisting(page: Page, isMobile: boolean): Promise<Locator> {
  const d = await openImportFromHeader(page, isMobile);
  await pickSingle(page);
  await waitForReview(d);
  await toConfirm(page, d);
  return d;
}

/**
 * The second half of an import. A committed import lands on the first chapter's
 * dashboard, while the recap waits on the collection: it lives in client state,
 * so reaching the collection must be a client-side navigation, never a reload.
 */
async function waitForRecap(page: Page) {
  await page.waitForURL(/\/app\/projects\/\d+\//, { timeout: 60_000 });
  await waitForAppReady(page);
  if (!page.url().includes('/collection')) {
    const collection = new URL(page.url()).pathname.replace(/(\/app\/projects\/\d+)\/.*/, '$1/collection');
    await page.evaluate((to) => (window as unknown as { useNuxtApp: () => { $router: { push: (to: string) => Promise<unknown> } } })
      .useNuxtApp().$router.push(to), collection);
    await page.waitForURL(/\/collection/, { timeout: 30_000 });
  }
  await expect(byId(page, 'first-import-recap')).toBeVisible({ timeout: 30_000 });
  await hideToasts(page);
  await settle(page, 2500);
}

/** Runs the whole import on `scenario` and ends on the collection page, where its recap is shown. */
async function importAndLand(page: Page, scenario: Scenario, tweak?: Tweak) {
  const d = await importedWork(page, scenario, tweak);
  await submitStory(page, d);
  await waitForRecap(page);
}

// ---------------------------------------------------------------------------
// Tables of single-state captures
// ---------------------------------------------------------------------------

const SINGLE_CHAPTER = [{ title: TITLE, words: 9000 }];
const WHOLE_MANUSCRIPT = [{ title: 'Le roman entier', words: 48000 }];
const FAIL_IMPORT = (status: number, body: unknown): RouteOverride => ({ match: 'import/chapters', method: 'POST', status, body });
const slowOverride = (match: string, body: unknown): RouteOverride => ({ match, method: 'POST', delayMs: 60_000, body });

const MANUSCRIPT_STATES: Array<{
  name: string; world: Scenario; pick: (page: Page) => Promise<void>; waitFor: string; settleMs: number; shot: string;
}> = [
  {
    name: 'analysis in progress', waitFor: 'analyzing', settleMs: 700, shot: '03c-manuscript-analyzing',
    world: world('analyzing', { extra: [slowOverride('import/analyze', analysisOf('les-heures-bleues.md', THREE))] }),
    pick: (page) => pickSingle(page),
  },
  { name: 'several files', world: world('multi'), pick: pickMulti, waitFor: 'split-summary', settleMs: 900, shot: '03e-manuscript-multi' },
  {
    name: 'no title found', waitFor: 'no-title-warning', settleMs: 800, shot: '03f-manuscript-no-title',
    world: world('no-title', { chapters: SINGLE_CHAPTER, analysis: analysisOf('roman.md', SINGLE_CHAPTER, 'single') }),
    pick: (page) => pickSingle(page, 'roman.md'),
  },
  {
    name: 'analysis failed', waitFor: 'analysis-failed', settleMs: 700, shot: '03h-manuscript-analysis-failed',
    world: world('analysis-failed', { extra: [{ match: 'import/analyze', method: 'POST', status: 500, body: { detail: 'boom' } }] }),
    pick: (page) => pickSingle(page, 'roman.md'),
  },
];

const PROGRESS_STATES: Array<{ name: string; world: Scenario; reached: (d: Locator) => Promise<void>; shot: string }> = [
  {
    name: 'creating the project', shot: '06a-progress-creating',
    world: world('progress-create', { chapters: TWELVE, extra: [slowOverride('projects', project(NEW_ID))] }),
    reached: (d) => expect(byId(d, 'create-progress')).toBeVisible({ timeout: 10_000 }),
  },
  {
    name: 'importing the chapters', shot: '06b-progress-importing',
    world: world('progress-import', { chapters: TWELVE, extra: [slowOverride('import/chapters', importBody(TWELVE))] }),
    reached: (d) => expect(byId(d, 'create-progress').locator('li[data-state="done"]')).toHaveCount(1, { timeout: 15_000 }),
  },
];

/** `waitFor` is what the page must show before the capture, beyond the recap itself. */
const RECAP_STATES: Array<{ name: string; world: Scenario; shot: string; waitFor?: string }> = [
  { name: 'ok, with chapters outside the reading range', world: world('recap-ok', { chapters: TWELVE }), shot: '08a-recap-ok' },
  { name: 'nothing readable', world: world('recap-none', { chapters: TOO_SHORT }), shot: '08c-recap-none-readable' },
  {
    name: 'one unsplit manuscript', shot: '08d-recap-unsplit',
    world: world('recap-unsplit', { chapters: WHOLE_MANUSCRIPT, analysis: analysisOf('roman.md', WHOLE_MANUSCRIPT, 'single') }),
  },
  {
    name: 'server error', waitFor: 'recap-retry', shot: '08f-recap-error-server',
    world: world('recap-error-server', { chapters: THREE, extra: [FAIL_IMPORT(500, { detail: 'boom' })] }),
  },
  {
    name: 'plan limit', waitFor: 'recap-plans', shot: '08g-recap-error-plan',
    world: world('recap-error-plan', {
      chapters: THREE,
      extra: [FAIL_IMPORT(403, { detail: 'plan', code: 'billing.subscription_write_locked' })],
    }),
  },
];

const HOME_STATES = [
  { name: 'your project, empty', scenario: 'home-empty', over: {}, shot: '10a-home-project-empty' },
  { name: 'your project, import to resume', scenario: 'home-pending', over: { pendingImport: true }, shot: '10b-home-project-pending-import' },
];


test.use({ viewport: { width: 375, height: 760 }, actionTimeout: 20_000 });
test.setTimeout(300_000);

test('q6: where each door lands today and what a link would open', async ({ page }) => {
  await stage(page, world('q6'));
  await open(page, '/app/projects');
  await shot(page, 'q6-1-projects-empty');
  await byId(page, 'choice-import').click();
  await expect(byId(dialog(page), MANUSCRIPT_STEP)).toBeVisible({ timeout: 30_000 });
  await settle(page, 900);
  await shot(page, 'q6-2-import');
  await open(page, '/app/projects');
  await byId(page, 'choice-blank').click();
  await expect(byId(dialog(page), 'blank-modal')).toBeVisible({ timeout: 30_000 });
  await settle(page, 900);
  await shot(page, 'q6-3-blank');
});
