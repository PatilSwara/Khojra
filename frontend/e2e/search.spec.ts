import { test, expect, type Page } from "@playwright/test";
import type { Job, Match, Profile } from "../src/types";

const baseJob: Job = {
  id: "fixture-001",
  title: "Backend Engineering Intern",
  company: "Paperkite Labs",
  description: "Build Python APIs and write SQL queries for a fictional app.",
  skills: ["Python", "SQL"],
  location: "Bengaluru",
  work_mode: "hybrid",
  role: "backend",
  duration_months: 3,
  stipend_monthly_inr: 15000,
  graduation_years: [2028],
  eligible_countries: ["IN"],
  status: "active",
  synthetic: true,
  url: "https://example.invalid/jobs/1",
  imported_at: "2026-12-01T00:00:00Z",
};
const staleJob: Job = {
  ...baseJob,
  id: "fixture-002",
  title: "Data Analytics Intern",
  company: "Pebble Studio",
  skills: ["SQL"],
  location: "Pune",
  role: "data",
  duration_months: null,
  stipend_monthly_inr: null,
  graduation_years: null,
  eligible_countries: null,
  status: "stale",
};
const closedJob: Job = {
  ...baseJob,
  id: "fixture-003",
  title: "Closed Software Intern",
  company: "Cedar Works",
  status: "closed",
};
const storedJob: Job = {
  ...baseJob,
  id: "jsearch-test-001",
  title: "Kafka Backend Intern",
  company: "Stored Example",
  description: "Build Kafka APIs from a stored sample page.",
  skills: ["Python", "Kafka"],
  work_mode: "unknown",
  duration_months: null,
  stipend_monthly_inr: null,
  graduation_years: null,
  eligible_countries: null,
  status: "unknown",
  synthetic: false,
  source_provider: "jsearch",
  source_publisher: "Example source",
  source_country: "IN",
  observed_at: "2026-12-08T00:00:00Z",
  posted_at: "2026-12-01T00:00:00Z",
  url: "https://careers.example/jobs/kafka",
};
const matches: Match[] = [
  {
    job: baseJob,
    eligibility: {
      status: "compatible",
      checks: [
        {
          field: "country",
          status: "compatible",
          reason: "India is eligible.",
        },
        {
          field: "graduation_year",
          status: "compatible",
          reason: "2028 is accepted.",
        },
      ],
    },
    ranking: {
      score: 12.3,
      components: {
        keyword: 3,
        skills: 4,
        role: 2,
        location: 1,
        work_mode: 1,
        duration: 0.8,
        stipend: 0.5,
      },
    },
    reasons: [
      {
        kind: "match",
        text: "Python and SQL match your skills.",
        evidence_field: "skills",
      },
    ],
    saved: false,
  },
  {
    job: staleJob,
    eligibility: {
      status: "unknown",
      checks: [
        {
          field: "country",
          status: "unknown",
          reason: "Country eligibility is not stated.",
        },
      ],
    },
    ranking: { score: 4.2, components: { keyword: 1, skills: 2, role: 1.2 } },
    reasons: [
      {
        kind: "unknown",
        text: "Country eligibility needs checking.",
        evidence_field: "eligible_countries",
      },
    ],
    saved: false,
  },
];
const emptyProfile: Profile = {
  skills: [],
  graduation_year: null,
  country_code: "IN",
  preferred_roles: [],
  preferred_locations: [],
  preferred_work_modes: [],
  max_duration_months: null,
  min_stipend_monthly_inr: null,
  hard_constraints: {
    duration: false,
    stipend: false,
    location: false,
    work_mode: false,
  },
};

async function localDemo(
  page: Page,
  options: { failFirstSession?: boolean; stored?: boolean } = {},
) {
  let profile = structuredClone(emptyProfile);
  const saved = new Set([closedJob.id]);
  let sessionActive = false;
  let sessionsStarted = 0;
  let failedSessionStartsRemaining = options.failFirstSession ? 2 : 0;
  let failSessionDelete = false;
  let failProfileSave = false;
  let expireNextProfileSave = false;
  let failMatches = false;
  let failSavedLoad = false;
  let expireNextMatch = false;
  let expireNextSavedLoad = false;
  let failSave = false;
  const externalRequests: string[] = [];
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (["127.0.0.1", "localhost"].includes(url.hostname))
      return route.continue();
    externalRequests.push(url.href);
    return route.abort();
  });
  await page.route("**/api/**", (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();
    const reply = (body: unknown) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    if (path === "/api/health")
      return reply({
        status: "ok",
        mode: options.stored ? "stored-offline" : "synthetic-offline",
        provider_calls: 0,
      });
    if (path === "/api/session" && method === "POST") {
      if (failedSessionStartsRemaining > 0) {
        failedSessionStartsRemaining -= 1;
        return route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Local database is unavailable." }),
        });
      }
      if (!sessionActive) {
        sessionActive = true;
        sessionsStarted += 1;
      }
      return reply({ mode: "anonymous-local-demo" });
    }
    if (path === "/api/session" && method === "DELETE") {
      if (failSessionDelete) {
        failSessionDelete = false;
        return route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Could not delete demo data." }),
        });
      }
      sessionActive = false;
      profile = structuredClone(emptyProfile);
      saved.clear();
      return reply({ deleted: true });
    }
    if (path === "/api/profile" && method === "GET") return reply(profile);
    if (path === "/api/profile" && method === "PUT") {
      if (expireNextProfileSave) {
        expireNextProfileSave = false;
        sessionActive = false;
        profile = structuredClone(emptyProfile);
        saved.clear();
        return route.fulfill({
          status: 401,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Session expired." }),
        });
      }
      if (failProfileSave) {
        failProfileSave = false;
        return route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Profile storage is unavailable." }),
        });
      }
      profile = request.postDataJSON() as Profile;
      return reply(profile);
    }
    if (path === "/api/facets")
      return reply({
        locations: ["Bengaluru", "Pune"],
        roles: ["backend", "data"],
      });
    if (path === "/api/saved-jobs" && method === "GET") {
      if (expireNextSavedLoad) {
        expireNextSavedLoad = false;
        sessionActive = false;
        profile = structuredClone(emptyProfile);
        saved.clear();
        return route.fulfill({
          status: 401,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Session expired." }),
        });
      }
      if (failSavedLoad) {
        failSavedLoad = false;
        return route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({
            detail: "Saved jobs are temporarily unavailable.",
          }),
        });
      }
      return reply({
        items: [baseJob, staleJob, closedJob].filter((job) =>
          saved.has(job.id),
        ),
      });
    }
    if (path.startsWith("/api/saved-jobs/")) {
      if (failSave) {
        failSave = false;
        return route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Local storage is unavailable." }),
        });
      }
      const id = decodeURIComponent(path.split("/").at(-1) || "");
      if (method === "PUT") saved.add(id);
      if (method === "DELETE") saved.delete(id);
      return reply({ job_id: id, saved: saved.has(id) });
    }
    if (path === "/api/matches") {
      if (expireNextMatch) {
        expireNextMatch = false;
        sessionActive = false;
        profile = structuredClone(emptyProfile);
        saved.clear();
        return route.fulfill({
          status: 401,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Session expired." }),
        });
      }
      if (failMatches) {
        failMatches = false;
        return route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({
            detail: "Search is temporarily unavailable.",
          }),
        });
      }
      const retrieval = url.searchParams.get("retrieval") || "keyword";
      const rows =
        url.searchParams.get("strict") === "true"
          ? matches.slice(0, 1)
          : matches;
      const items =
        url.searchParams.get("q") === "no-results"
          ? []
          : options.stored
            ? [...rows, { ...matches[1], job: storedJob }]
            : rows;
      return reply({
        items,
        total: items.length,
        page: 1,
        page_size: 6,
        mode: `personalized-${retrieval}`,
        retrieval_mode: retrieval,
        synthetic: !options.stored,
      });
    }
    if (path === "/api/search") {
      const items =
        url.searchParams.get("q") === "no-results"
          ? []
          : options.stored
            ? [baseJob, staleJob, storedJob]
            : [baseJob, staleJob];
      return reply({
        items,
        total: items.length,
        page: 1,
        page_size: 6,
        mode: "keyword",
        synthetic: !options.stored,
      });
    }
    return route.fulfill({ status: 404, body: "Not found" });
  });
  await page.goto("/");
  if (options.failFirstSession)
    await expect(
      page.getByRole("heading", { name: "Couldn’t start the local demo" }),
    ).toBeVisible();
  else
    await expect(
      page.getByText(
        options.stored ? "3 stored matches" : "2 fictional matches",
      ),
    ).toBeVisible();
  return {
    externalRequests,
    getProfile: () => profile,
    getSessionsStarted: () => sessionsStarted,
    getSavedIds: () => [...saved],
    failNextSave: () => {
      failSave = true;
    },
    failNextSessionDelete: () => {
      failSessionDelete = true;
    },
    failNextProfileSave: () => {
      failProfileSave = true;
    },
    expireOnNextProfileSave: () => {
      expireNextProfileSave = true;
    },
    failNextMatch: () => {
      failMatches = true;
    },
    failNextSavedLoad: () => {
      failSavedLoad = true;
    },
    expireOnNextMatch: () => {
      expireNextMatch = true;
    },
    expireOnNextSavedLoad: () => {
      expireNextSavedLoad = true;
    },
  };
}

test("match details explain eligibility and relative ranking", async ({
  page,
}) => {
  const demo = await localDemo(page);
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  await expect(page.getByText("Listing status unverified")).toBeVisible();
  await page.screenshot({
    path: "test-results/stage4-desktop.png",
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "Backend Engineering Intern", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText("12.30 relative ranking points")).toBeVisible();
  await expect(dialog.getByText("India is eligible.")).toBeVisible();
  await dialog.getByText("Ranking components").click();
  await expect(
    dialog.locator("details").getByText("Duration", { exact: true }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByLabel("Only confirmed eligibility").check();
  await expect(page.getByText("1 fictional matches")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Data Analytics Intern" }),
  ).toHaveCount(0);
  expect(demo.externalRequests).toEqual([]);
});

test("stored listings remain distinct from fictional demo cards", async ({
  page,
}) => {
  const demo = await localDemo(page, { stored: true });
  await expect(page.getByText("Stored source listings")).toBeVisible();
  await expect(page.getByText("Demo", { exact: true })).toHaveCount(2);
  await page
    .getByRole("button", { name: "Kafka Backend Intern", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("Job listing")).toBeVisible();
  await expect(dialog.getByText(/Source: Example source/)).toBeVisible();
  await expect(
    dialog.getByText(/Verify the listing before applying/),
  ).toBeVisible();
  await expect(
    dialog.getByRole("link", { name: /Open application link/ }),
  ).toHaveAttribute("href", "https://careers.example/jobs/kafka");
  expect(demo.externalRequests).toEqual([]);
});

test("profile saves supported roles and clears empty hard requirements", async ({
  page,
}) => {
  const demo = await localDemo(page);
  await page.getByRole("button", { name: "Your profile" }).click();
  await expect(page.getByLabel("Locations must match")).toBeDisabled();
  await expect(page.getByLabel("Work mode must match")).toBeDisabled();
  await expect(page.getByLabel("Duration must match")).toBeDisabled();
  await expect(page.getByLabel("Stipend must match")).toBeDisabled();
  await page.getByLabel("Backend", { exact: true }).check();
  await page.getByLabel("AI", { exact: true }).check();
  await page.getByLabel("Skills", { exact: true }).fill("Python, SQL");
  await page.getByLabel("Preferred locations").fill("Bengaluru");
  await page.getByLabel("Locations must match").check();
  await page.getByLabel("Preferred locations").clear();
  await expect(page.getByLabel("Locations must match")).not.toBeChecked();
  await expect(page.getByLabel("Locations must match")).toBeDisabled();
  await page.getByLabel("Hybrid", { exact: true }).check();
  await page.getByLabel("Work mode must match").check();
  await page.getByLabel("Maximum duration (months)").fill("3");
  await page.getByLabel("Duration must match").check();
  await page.getByLabel("Maximum duration (months)").clear();
  await expect(page.getByLabel("Duration must match")).toBeDisabled();
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Profile saved" }),
  ).toBeVisible();
  expect(demo.getProfile().preferred_roles).toEqual(["backend", "ai"]);
  expect(demo.getProfile().hard_constraints.location).toBe(false);
  expect(demo.getProfile().hard_constraints.duration).toBe(false);
  expect(demo.getProfile().hard_constraints.work_mode).toBe(true);
  await page.reload();
  await page.getByRole("button", { name: "Your profile" }).click();
  await expect(page.getByLabel("Backend", { exact: true })).toBeChecked();
  await expect(page.getByLabel("Work mode must match")).toBeChecked();
  expect(demo.externalRequests).toEqual([]);
});

test("keyword baseline stays separate and saved closed jobs keep status", async ({
  page,
}) => {
  const demo = await localDemo(page);
  await page.getByRole("button", { name: "Keyword baseline" }).click();
  await expect(
    page.getByText(/Results use listing words and explicit filters/),
  ).toBeVisible();
  await expect(page.getByText("Match rank 1")).toHaveCount(0);
  await page
    .getByRole("button", { name: "Save Backend Engineering Intern" })
    .click();
  await page.getByRole("button", { name: "Saved", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Closed Software Intern", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Closed listing")).toBeVisible();
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Remove saved Backend Engineering Intern" })
    .click();
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toHaveCount(0);
  expect(demo.externalRequests).toEqual([]);
});

test("retrieval methods share a query and model errors are visible", async ({
  page,
}) => {
  const demo = await localDemo(page);
  const semantic = page.getByRole("button", { name: "Semantic", exact: true });
  const hybrid = page.getByRole("button", { name: "Hybrid", exact: true });
  await expect(semantic).toBeDisabled();
  await expect(hybrid).toBeDisabled();
  await page
    .getByLabel("Search internships", { exact: true })
    .fill("backend APIs");
  await page.getByRole("button", { name: "Search internships" }).click();
  await expect(semantic).toBeEnabled();
  const semanticResponse = page.waitForResponse((response) =>
    response.url().includes("retrieval=semantic"),
  );
  await semantic.click();
  await semanticResponse;
  await expect(
    page.getByText("semantic retrieval + profile ranking"),
  ).toBeVisible();
  const hybridResponse = page.waitForResponse((response) =>
    response.url().includes("retrieval=hybrid"),
  );
  await hybrid.click();
  await hybridResponse;
  await expect(
    page.getByText("hybrid retrieval + profile ranking"),
  ).toBeVisible();
  await page.route("**/api/matches?*retrieval=semantic*", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Local embedding model is missing." }),
    }),
  );
  await semantic.click();
  await expect(page.getByRole("alert")).toContainText(
    "Local embedding model is missing.",
  );
  await expect(
    page.getByText("hybrid retrieval + profile ranking"),
  ).toHaveCount(0);
  expect(demo.externalRequests).toEqual([]);
});

test("mobile layout remains usable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const demo = await localDemo(page);
  await expect(
    page.getByRole("heading", { name: "Find your starting point." }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/stage4-mobile.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Your profile" }).click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  expect(demo.externalRequests).toEqual([]);
});

test("a failed save reports the error without hiding matches", async ({
  page,
}) => {
  const demo = await localDemo(page);
  demo.failNextSave();
  await page
    .getByRole("button", { name: "Save Backend Engineering Intern" })
    .click();
  await expect(page.getByRole("alert")).toContainText(
    "Local storage is unavailable.",
  );
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  await expect(page.getByText("2 fictional matches")).toBeVisible();
  expect(demo.externalRequests).toEqual([]);
});

test("startup and search recover from local service errors", async ({
  page,
}) => {
  const demo = await localDemo(page, { failFirstSession: true });
  await expect(page.getByRole("alert")).toContainText(
    "Local database is unavailable.",
  );
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("2 fictional matches")).toBeVisible();
  demo.failNextMatch();
  await page
    .getByLabel("Search internships", { exact: true })
    .fill("backend APIs");
  await page.getByRole("button", { name: "Search internships" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "Search is temporarily unavailable.",
  );
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByLabel("Search internships", { exact: true }),
  ).toHaveValue("backend APIs");
  expect(demo.externalRequests).toEqual([]);
});

test("saved jobs and profile errors recover without losing state", async ({
  page,
}) => {
  const demo = await localDemo(page);
  demo.failNextSavedLoad();
  await page.getByRole("button", { name: "Saved", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText(
    "Saved jobs are temporarily unavailable.",
  );
  await expect(
    page.getByRole("button", { name: "Closed Software Intern", exact: true }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(
    page.getByRole("button", { name: "Closed Software Intern", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Your profile" }).click();
  await page.getByLabel("Skills", { exact: true }).fill("Python, SQL");
  demo.failNextProfileSave();
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "Profile storage is unavailable.",
  );
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue(
    "Python, SQL",
  );
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Profile saved" }),
  ).toBeVisible();
  expect(demo.getProfile().skills).toEqual(["Python", "SQL"]);
  expect(demo.externalRequests).toEqual([]);
});

test("profile, search, save, edit and reload keep local state", async ({
  page,
}) => {
  const demo = await localDemo(page);
  await page.getByRole("button", { name: "Your profile" }).click();
  await page.getByLabel("Skills", { exact: true }).fill("Python, SQL");
  await page.getByLabel("Backend", { exact: true }).check();
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Profile saved" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "View matches" }).click();
  await page
    .getByLabel("Search internships", { exact: true })
    .fill("backend APIs");
  await page.getByRole("button", { name: "Search internships" }).click();
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Save Backend Engineering Intern" })
    .click();
  await expect(
    page.getByRole("button", {
      name: "Remove saved Backend Engineering Intern",
    }),
  ).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Saved", exact: true }).click();
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Your profile" }).click();
  await page.getByLabel("Skills", { exact: true }).fill("SQL");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Profile saved" }),
  ).toBeVisible();
  await expect.poll(() => demo.getProfile().skills).toEqual(["SQL"]);
  await expect(
    page.getByRole("button", { name: "Save profile" }),
  ).toBeEnabled();
  await page.getByLabel("Skills", { exact: true }).fill("Python, SQL");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect.poll(() => demo.getProfile().skills).toEqual(["Python", "SQL"]);
  await page.reload();
  await page.getByRole("button", { name: "Your profile" }).click();
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue(
    "Python, SQL",
  );
  await page.getByRole("button", { name: "Saved", exact: true }).click();
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  expect(demo.externalRequests).toEqual([]);
});

test("reset requires confirmation and starts a fresh empty local demo", async ({
  page,
}) => {
  const demo = await localDemo(page);
  await page.getByRole("button", { name: "Your profile" }).click();
  await page.getByLabel("Skills", { exact: true }).fill("Python");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Profile saved" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Reset local demo data" }).click();
  await expect(
    page.getByRole("button", { name: "Delete profile and saved jobs" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue(
    "Python",
  );
  demo.failNextSessionDelete();
  await page.getByRole("button", { name: "Reset local demo data" }).click();
  await page
    .getByRole("button", { name: "Delete profile and saved jobs" })
    .click();
  await expect(page.getByRole("alert")).toContainText(
    "Could not delete demo data.",
  );
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue(
    "Python",
  );
  await page
    .getByRole("button", { name: "Delete profile and saved jobs" })
    .click();
  await expect(
    page.getByRole("status").filter({ hasText: "Fresh local demo started" }),
  ).toBeVisible();
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue("");
  expect(demo.getSessionsStarted()).toBe(2);
  expect(demo.getSavedIds()).toEqual([]);
  await page.getByRole("button", { name: "Saved", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "No saved jobs yet" }),
  ).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Your profile" }).click();
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue("");
  expect(demo.externalRequests).toEqual([]);
});

test("an expired match session starts fresh and clears old local data", async ({
  page,
}) => {
  const demo = await localDemo(page);
  await page.getByRole("button", { name: "Your profile" }).click();
  await page.getByLabel("Skills", { exact: true }).fill("Python");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Profile saved" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "View matches" }).click();
  await expect(
    page.getByRole("button", {
      name: "Backend Engineering Intern",
      exact: true,
    }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Save Backend Engineering Intern" })
    .click();
  demo.expireOnNextMatch();
  await page
    .getByLabel("Search internships", { exact: true })
    .fill("backend APIs");
  await page.getByRole("button", { name: "Search internships" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "A fresh session started" }),
  ).toBeVisible();
  await expect(page.getByText("2 fictional matches")).toBeVisible();
  await page.getByRole("button", { name: "Your profile" }).click();
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue("");
  await page.getByRole("button", { name: "Saved", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "No saved jobs yet" }),
  ).toBeVisible();
  expect(demo.getSessionsStarted()).toBe(2);
  expect(demo.externalRequests).toEqual([]);
});

test("an expired saved-list session recovers without stale cards", async ({
  page,
}) => {
  const demo = await localDemo(page);
  demo.expireOnNextSavedLoad();
  await page.getByRole("button", { name: "Saved", exact: true }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "A fresh session started" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "No saved jobs yet" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Closed Software Intern", exact: true }),
  ).toHaveCount(0);
  expect(demo.getSessionsStarted()).toBe(2);
  expect(demo.externalRequests).toEqual([]);
});

test("an expired profile write starts a fresh local session", async ({
  page,
}) => {
  const demo = await localDemo(page);
  await page.getByRole("button", { name: "Your profile" }).click();
  await page.getByLabel("Skills", { exact: true }).fill("Python");
  demo.expireOnNextProfileSave();
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "A fresh session started" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Your profile" }).click();
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue("");
  expect(demo.getSessionsStarted()).toBe(2);
  expect(demo.externalRequests).toEqual([]);
});
