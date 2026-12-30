import { test, expect } from "@playwright/test";

test.describe("About page", () => {
  test("shows 'no evaluation yet' when the API has none", async ({ page }) => {
    await page.route("**/api/meta", async (route) => {
      await route.fulfill({
        json: {
          title: "WHO Guidelines for Malaria",
          version_date: "2026-09-10",
          licence: "CC BY-NC-SA 3.0 IGO",
          latest_evaluation: null,
        },
      });
    });
    await page.goto("/about/");
    await expect(page.getByRole("heading", { name: "How it works" })).toBeVisible();
    await expect(page.getByTestId("no-evaluation")).toBeVisible();
    await expect(page.getByTestId("no-evaluation")).toContainText("No evaluation run has been recorded yet");
  });

  test("still renders licence section when /api/meta is unreachable", async ({ page }) => {
    await page.route("**/api/meta", async (route) => {
      await route.abort("failed");
    });
    await page.goto("/about/");
    const licenceHeading = page.getByRole("heading", { name: "Licence" });
    await expect(licenceHeading).toBeVisible();
    await expect(licenceHeading.locator("~ p").first()).toContainText("WHO Guidelines for Malaria");
    await expect(page.getByTestId("no-evaluation")).toBeVisible();
  });

  test("does not fabricate a score, even if meta omits latest_evaluation", async ({ page }) => {
    await page.route("**/api/meta", async (route) => {
      await route.fulfill({ status: 500, json: { detail: "error" } });
    });
    await page.goto("/about/");
    await expect(page.getByTestId("no-evaluation")).toBeVisible();
  });
});
