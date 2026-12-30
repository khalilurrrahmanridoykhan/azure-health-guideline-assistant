import { test, expect } from "@playwright/test";
import { mockDocumentMap, SAMPLE_DOCUMENT_MAP } from "./fixtures";

test.describe("About page", () => {
  test("shows 'no evaluation yet' when the API has none", async ({ page }) => {
    await mockDocumentMap(page);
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

  test("renders the what's-indexed breakdown from real group data", async ({ page }) => {
    await mockDocumentMap(page);
    await page.route("**/api/meta", async (route) => {
      await route.fulfill({ json: { title: "t", version_date: "2026-01-01", licence: "l", latest_evaluation: null } });
    });
    await page.goto("/about/");
    const indexedSection = page.locator("section").filter({ has: page.getByRole("heading", { name: "What's indexed" }) });
    for (const group of SAMPLE_DOCUMENT_MAP.groups) {
      await expect(indexedSection).toContainText(group.label);
    }
  });

  test("still renders licence section when /api/meta and /api/document-map are unreachable", async ({ page }) => {
    await page.route("**/api/meta", async (route) => {
      await route.abort("failed");
    });
    await page.route("**/api/document-map", async (route) => {
      await route.abort("failed");
    });
    await page.goto("/about/");
    const licenceSection = page.locator("section").filter({ has: page.getByRole("heading", { name: "Licence" }) });
    await expect(licenceSection).toBeVisible();
    await expect(licenceSection).toContainText("WHO Guidelines for Malaria");
    await expect(page.getByTestId("no-evaluation")).toBeVisible();
  });

  test("does not fabricate a score, even if meta omits latest_evaluation", async ({ page }) => {
    await mockDocumentMap(page);
    await page.route("**/api/meta", async (route) => {
      await route.fulfill({ status: 500, json: { detail: "error" } });
    });
    await page.goto("/about/");
    await expect(page.getByTestId("no-evaluation")).toBeVisible();
  });
});
