import { Page } from "@playwright/test";

export const SAMPLE_DOCUMENT_MAP = {
  total_pages: 12,
  total_chunks: 30,
  pages: Array.from({ length: 12 }, (_, i) => {
    const pdf_page = i + 1;
    const group =
      pdf_page <= 4 ? "prevention" : pdf_page <= 8 ? "case_management" : "unclassified";
    return {
      pdf_page,
      printed_page: pdf_page,
      chunk_count: pdf_page === 6 ? 5 : (pdf_page % 3) + 1,
      group,
    };
  }),
  groups: [
    { group: "prevention", label: "Prevention", chunk_count: 12, page_count: 4, first_page: 1, last_page: 4 },
    { group: "case_management", label: "Case management", chunk_count: 10, page_count: 4, first_page: 5, last_page: 8 },
    { group: "unclassified", label: "Reference tables & detailed guidance", chunk_count: 8, page_count: 4, first_page: 9, last_page: 12 },
  ],
};

export async function mockDocumentMap(page: Page) {
  await page.route("**/api/document-map", async (route) => {
    await route.fulfill({ json: SAMPLE_DOCUMENT_MAP });
  });
}
