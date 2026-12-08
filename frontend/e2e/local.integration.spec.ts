import { expect, test, type Page } from "@playwright/test";

// Opt-in: requires the local database, imported fictional jobs and current API process.
test.skip(
  process.env.KHOJRA_REAL_E2E !== "1",
  "Run with KHOJRA_REAL_E2E=1 against the local API.",
);

const appUrl = "http://127.0.0.1:5173";

async function blockExternal(page: Page, requests: string[]) {
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (["127.0.0.1", "localhost"].includes(url.hostname))
      return route.continue();
    requests.push(url.href);
    return route.abort();
  });
}

test("two anonymous browsers keep profiles and saves separate across reset", async ({
  browser,
}) => {
  const first = await browser.newContext({ baseURL: appUrl });
  const second = await browser.newContext({ baseURL: appUrl });
  const firstPage = await first.newPage();
  const secondPage = await second.newPage();
  const externalRequests: string[] = [];
  await blockExternal(firstPage, externalRequests);
  await blockExternal(secondPage, externalRequests);
  try {
    await Promise.all([firstPage.goto("/"), secondPage.goto("/")]);
    await expect(
      firstPage.getByRole("heading", { name: "Find your starting point." }),
    ).toBeVisible();
    await expect(
      secondPage.getByRole("heading", { name: "Find your starting point." }),
    ).toBeVisible();

    await firstPage.getByRole("button", { name: "Your profile" }).click();
    await firstPage.getByLabel("Skills", { exact: true }).fill("Python, SQL");
    await firstPage.getByRole("button", { name: "Save profile" }).click();
    await expect(
      firstPage.getByRole("status").filter({ hasText: "Profile saved" }),
    ).toBeVisible();

    await secondPage.getByRole("button", { name: "Your profile" }).click();
    await expect(secondPage.getByLabel("Skills", { exact: true })).toHaveValue(
      "",
    );
    await secondPage.getByLabel("Skills", { exact: true }).fill("Java");
    await secondPage.getByRole("button", { name: "Save profile" }).click();
    await expect(
      secondPage.getByRole("status").filter({ hasText: "Profile saved" }),
    ).toBeVisible();

    await firstPage.getByRole("button", { name: "Discover" }).click();
    await firstPage.getByRole("button", { name: "Keyword baseline" }).click();
    await firstPage
      .getByLabel("Search internships", { exact: true })
      .fill("Backend Engineering Intern");
    await firstPage.getByRole("button", { name: "Search internships" }).click();
    await expect(
      firstPage.getByRole("button", {
        name: "Backend Engineering Intern",
        exact: true,
      }),
    ).toBeVisible();
    await firstPage
      .getByRole("button", { name: "Save Backend Engineering Intern" })
      .click();
    await firstPage.getByRole("button", { name: "Saved", exact: true }).click();
    await expect(
      firstPage.getByRole("button", {
        name: "Backend Engineering Intern",
        exact: true,
      }),
    ).toBeVisible();

    await secondPage
      .getByRole("button", { name: "Saved", exact: true })
      .click();
    await expect(
      secondPage.getByRole("heading", { name: "No saved jobs yet" }),
    ).toBeVisible();
    await firstPage.reload();
    await firstPage.getByRole("button", { name: "Saved", exact: true }).click();
    await expect(
      firstPage.getByRole("button", {
        name: "Backend Engineering Intern",
        exact: true,
      }),
    ).toBeVisible();

    await firstPage.getByRole("button", { name: "Your profile" }).click();
    await firstPage
      .getByRole("button", { name: "Reset local demo data" })
      .click();
    await firstPage
      .getByRole("button", { name: "Delete profile and saved jobs" })
      .click();
    await expect(
      firstPage
        .getByRole("status")
        .filter({ hasText: "Fresh local demo started" }),
    ).toBeVisible();
    await expect(firstPage.getByLabel("Skills", { exact: true })).toHaveValue(
      "",
    );
    await firstPage.getByRole("button", { name: "Saved", exact: true }).click();
    await expect(
      firstPage.getByRole("heading", { name: "No saved jobs yet" }),
    ).toBeVisible();

    await secondPage.reload();
    await secondPage.getByRole("button", { name: "Your profile" }).click();
    await expect(secondPage.getByLabel("Skills", { exact: true })).toHaveValue(
      "Java",
    );
    expect(externalRequests).toEqual([]);
  } finally {
    await Promise.allSettled([
      first.request.delete(`${appUrl}/api/session`, {
        headers: { Origin: appUrl },
      }),
      second.request.delete(`${appUrl}/api/session`, {
        headers: { Origin: appUrl },
      }),
    ]);
    await Promise.all([first.close(), second.close()]);
  }
});
