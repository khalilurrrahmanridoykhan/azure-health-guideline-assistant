import { test, expect, Page } from "@playwright/test";
import { mockDocumentMap } from "./fixtures";

const QUESTION = "What is the dose of artemether-lumefantrine for a 10 kg child?";

async function fillAndSubmit(page: Page, question: string) {
  await page.getByLabel("Your question").fill(question);
  await page.getByRole("button", { name: "Send" }).click();
}

test.beforeEach(async ({ page }) => {
  await mockDocumentMap(page);
});

test.describe("Atlas page", () => {
  test("idle state shows the map, the chat and the disclaimer, nothing answered yet", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "The WHO malaria guideline, mapped." })).toBeVisible();
    await expect(page.getByRole("note")).toContainText("Not medical advice");
    await expect(page.getByTestId("atlas-panel").locator('[data-testid="atlas-page-mark"]')).toHaveCount(12);
    await expect(page.getByTestId("atlas-legend")).toContainText("Prevention");
    for (const testid of [
      "state-loading",
      "state-waking-up",
      "state-not-found",
      "state-limit-reached",
      "state-error",
      "state-answered",
    ]) {
      await expect(page.getByTestId(testid)).toHaveCount(0);
    }
  });

  test("hovering a page mark shows its tooltip", async ({ page }) => {
    await page.goto("/");
    await page.locator('[data-testid="atlas-page-mark"][data-page="6"]').hover();
    await expect(page.getByTestId("atlas-tooltip")).toContainText("Page 6");
    await expect(page.getByTestId("atlas-tooltip")).toContainText("5 indexed passages");
  });

  test("clicking a legend item dims pages outside that group", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("atlas-legend").getByRole("button", { name: /Prevention/ }).click();
    const preventionMark = page.locator('[data-testid="atlas-page-mark"][data-page="1"]');
    const caseMark = page.locator('[data-testid="atlas-page-mark"][data-page="5"]');
    await expect(preventionMark.locator("line")).toHaveAttribute("opacity", "0.88");
    await expect(caseMark.locator("line")).toHaveAttribute("opacity", "0.16");
  });

  test("loading state appears right after submit", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 2000));
      await route.fulfill({ json: { status: "not_found", claims: [] } });
    });
    await page.goto("/");
    await fillAndSubmit(page, QUESTION);
    await expect(page.getByTestId("state-loading")).toBeVisible();
  });

  test("waking_up state appears after 4s if still loading", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 6000));
      await route.fulfill({ json: { status: "not_found", claims: [] } });
    });
    await page.goto("/");
    await fillAndSubmit(page, QUESTION);
    await expect(page.getByTestId("state-loading")).toBeVisible();
    await expect(page.getByTestId("state-waking-up")).toBeVisible({ timeout: 10000 });
  });

  test("answered state renders citations and highlights the cited page on the map", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await route.fulfill({
        json: {
          status: "answered",
          claims: [
            {
              text: "For a child weighing 10 kg, the dose is 20 mg artemether + 120 mg lumefantrine per dose.",
              chunk_id: 3302,
              quote: "5 to < 15 20 + 120",
              pdf_page: 6,
              printed_page: 6,
              section_path: "Annex 7: Dosing tables",
            },
          ],
        },
      });
    });
    await page.goto("/");
    await fillAndSubmit(page, QUESTION);
    const answered = page.getByTestId("state-answered");
    await expect(answered).toBeVisible();
    await expect(answered).toContainText("20 mg artemether");
    await expect(answered).toContainText("5 to < 15 20 + 120");
    await expect(page.locator('[data-testid="atlas-page-mark"][data-page="6"]')).toHaveAttribute(
      "data-highlighted",
      "true",
    );
  });

  test("not_found state shown when the guideline has no answer", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await route.fulfill({ json: { status: "not_found", claims: [] } });
    });
    await page.goto("/");
    await fillAndSubmit(page, "What is the capital of France?");
    await expect(page.getByTestId("state-not-found")).toBeVisible();
  });

  test("limit_reached state shown on HTTP 429", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await route.fulfill({ status: 429, json: { detail: "rate limited" } });
    });
    await page.goto("/");
    await fillAndSubmit(page, QUESTION);
    await expect(page.getByTestId("state-limit-reached")).toBeVisible();
  });

  test("error state shown on server failure", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await route.fulfill({ status: 500, json: { detail: "boom" } });
    });
    await page.goto("/");
    await fillAndSubmit(page, QUESTION);
    await expect(page.getByTestId("state-error")).toBeVisible();
  });

  test("error state shown when the request cannot reach the server", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await route.abort("failed");
    });
    await page.goto("/");
    await fillAndSubmit(page, QUESTION);
    await expect(page.getByTestId("state-error")).toBeVisible();
  });

  test("client-side validation rejects a too-short question without calling the API", async ({ page }) => {
    let called = false;
    await page.route("**/api/ask", async (route) => {
      called = true;
      await route.fulfill({ json: { status: "not_found", claims: [] } });
    });
    await page.goto("/");
    await page.getByLabel("Your question").fill("hi");
    await expect(page.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(called).toBe(false);
  });

  test("example question buttons submit directly", async ({ page }) => {
    await page.route("**/api/ask", async (route) => {
      await route.fulfill({ json: { status: "not_found", claims: [] } });
    });
    await page.goto("/");
    await page
      .getByRole("button", { name: "Is tafenoquine recommended for pregnant women?" })
      .click();
    await expect(page.getByTestId("state-not-found")).toBeVisible();
  });
});
