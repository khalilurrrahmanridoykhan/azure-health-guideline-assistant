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

  test("renders a saved evaluation run's real measures, date and commit", async ({ page }) => {
    await mockDocumentMap(page);
    const measure = { value: 1.0, target: 0.9, n: 35 };
    const belowTarget = { value: 0.5882, target: 0.85, n: 17 };
    const measureSet = {
      retrieval_hit_at_8: measure,
      citation_accuracy: measure,
      answer_correctness: belowTarget,
      refusal_accuracy: measure,
    };
    await page.route("**/api/meta", async (route) => {
      await route.fulfill({
        json: {
          title: "WHO Guidelines for Malaria",
          version_date: "2026-09-10",
          licence: "CC BY-NC-SA 3.0 IGO",
          latest_evaluation: {
            date: "2026-12-30T17:34:18.971035+00:00",
            git_commit: "4f210ffabcdef1234567890",
            chat_model: "gpt-4.1-mini",
            embedding_model: "text-embedding-3-small",
            num_questions: 50,
            measures: { overall: measureSet, tune: measureSet, report: measureSet },
            failures: ["q33", "q01", "q05"],
          },
        },
      });
    });
    await page.goto("/about/");
    const evalSection = page.getByTestId("evaluation-summary");
    await expect(evalSection).toBeVisible();
    await expect(page.getByTestId("no-evaluation")).toHaveCount(0);
    await expect(evalSection).toContainText("4f210ff");
    await expect(evalSection).toContainText("Retrieval hit@8");
    await expect(evalSection).toContainText("100%");
    await expect(evalSection).toContainText("58.8%");
    await expect(evalSection).toContainText("3 of 50");
  });

  test("shows the first-run score alongside the corrected one, with an explanation", async ({ page }) => {
    await mockDocumentMap(page);
    const corrected = {
      retrieval_hit_at_8: { value: 1.0, target: 0.9, n: 17 },
      citation_accuracy: { value: 1.0, target: 0.85, n: 17 },
      answer_correctness: { value: 0.5882, target: 0.8, n: 17 },
      refusal_accuracy: { value: 1.0, target: 0.9, n: 8 },
    };
    const firstRun = {
      retrieval_hit_at_8: { value: 0.7647, target: 0.9, n: 17 },
      citation_accuracy: { value: 0.5333, target: 0.85, n: 17 },
      answer_correctness: { value: 0.5882, target: 0.8, n: 17 },
      refusal_accuracy: { value: 1.0, target: 0.9, n: 8 },
    };
    await page.route("**/api/meta", async (route) => {
      await route.fulfill({
        json: {
          title: "WHO Guidelines for Malaria",
          version_date: "2026-09-10",
          licence: "CC BY-NC-SA 3.0 IGO",
          latest_evaluation: {
            date: "2026-12-30T17:34:18.971035+00:00",
            git_commit: "4f210ffabcdef1234567890",
            chat_model: "gpt-4.1-mini",
            embedding_model: "text-embedding-3-small",
            num_questions: 25,
            measures: { overall: corrected, tune: corrected, report: corrected },
            failures: [],
            first_run_measures: { overall: firstRun, tune: firstRun, report: firstRun },
          },
        },
      });
    });
    await page.goto("/about/");
    const evalSection = page.getByTestId("evaluation-summary");
    await expect(evalSection).toBeVisible();
    await expect(evalSection).toContainText("100%");
    await expect(evalSection).toContainText("76.5%");
    await expect(evalSection).toContainText("53.3%");
    await expect(page.getByTestId("evaluation-correction-note")).toBeVisible();
  });
});
