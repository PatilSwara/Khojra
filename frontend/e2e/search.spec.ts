import { test, expect } from "@playwright/test";
test.beforeEach(async ({ page }) => {
  await page.route("**/*", (route) => {
    const u = new URL(route.request().url());
    return ["127.0.0.1", "localhost"].includes(u.hostname)
      ? route.continue()
      : route.abort();
  });
  await page.goto("/");
  await expect(page.getByText("12 fictional internships")).toBeVisible();
});
test("search, filters, details and empty state", async ({ page }) => {
  await page.getByLabel("Search internships", { exact: true }).fill("Java");
  await page.getByRole("button", { name: "Search internships" }).click();
  await expect(
    page.getByRole("button", { name: "Java Development Intern", exact: true }),
  ).toBeVisible();
  await expect(page.locator("article")).toHaveCount(1);
  await page.getByRole("button", { name: "View details" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: "Close job details" }).click();
  await page
    .getByRole("combobox", { name: "Location", exact: true })
    .selectOption("Pune");
  await expect(
    page.getByText("No opportunities with these filters"),
  ).toBeVisible();
  await page.getByRole("button", { name: "Clear search and filters" }).click();
  await expect(page.getByText("12 fictional internships")).toBeVisible();
});
test("profile draft persists without affecting search", async ({ page }) => {
  await page.getByRole("button", { name: "Your profile" }).click();
  await page.getByLabel("Skills", { exact: true }).fill("Python, SQL");
  await page.getByRole("button", { name: "Save local draft" }).click();
  await expect(page.getByRole("status")).toContainText("Draft saved");
  await page.reload();
  await page.getByRole("button", { name: "Your profile" }).click();
  await expect(page.getByLabel("Skills", { exact: true })).toHaveValue(
    "Python, SQL",
  );
});
test("mobile has no horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.getByRole("heading", { name: "Find your starting point." }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});
