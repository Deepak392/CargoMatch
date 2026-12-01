// Journeys A, B, C from PRD §8 against the live API with synthetic providers.
import {expect, test, type Page} from "@playwright/test";

const API = process.env.E2E_API_URL || "http://localhost:8000";
const ADMIN = process.env.ADMIN_TOKEN || "";
const TEXT = "Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm. Shock protection required and anti-static packing preferred.";

async function search(page: Page, text = TEXT) {
  await page.goto(`/ship?text=${encodeURIComponent(text)}`);
  await expect(page.getByText("Ready to search")).toBeVisible();
  await page.getByRole("button", {name: "Find providers"}).click();
  await page.waitForURL(/\/results\//);
  await expect(page.getByRole("heading", {name: /Eligible \(\d+\)/})).toBeVisible();
}

test("A: describe, review, edit, rank, compare", async ({page}) => {
  // Clarification path first: incomplete text asks for details and blocks searching.
  await page.goto("/ship?text=" + encodeURIComponent("Move 2 servers from Taramani to Guindy tomorrow morning, careful handling."));
  await expect(page.getByText("Needs details")).toBeVisible();
  await expect(page.getByRole("button", {name: "Find providers"})).toBeDisabled();
  // Fill the missing fields in the form and re-check.
  await page.getByLabel("Total weight (kg)").fill("50");
  for (const [n, v] of [["Length", "60"], ["Width", "45"], ["Height", "20"]]) await page.getByLabel(n).fill(v);
  await page.getByRole("button", {name: "Re-check details"}).click();
  await expect(page.getByText("Ready to search")).toBeVisible();

  await search(page);
  const cards = page.getByTestId("ranked-provider");
  expect(await cards.count()).toBeGreaterThanOrEqual(2);
  await expect(page.getByText("Synthetic").first()).toBeVisible();
  await expect(page.getByText(/Unconfirmed \(\d+\)/)).toBeVisible();
  await expect(page.getByText(/Excluded \(\d+\)/)).toBeVisible();
  const boxes = page.getByRole("checkbox", {name: "Compare"});
  await boxes.nth(0).check(); await boxes.nth(1).check();
  await page.getByRole("button", {name: "Compare", exact: true}).click();
  await page.waitForURL(/\/compare\?/);
  await expect(page.getByRole("heading", {name: "Compare providers"})).toBeVisible();
  await expect(page.getByRole("cell", {name: "Handling capabilities"})).toBeVisible();
  await page.getByRole("button", {name: "Explain the differences"}).click();
  await expect(page.getByTestId("explanation")).toBeVisible();
});

test("B: inspect evidence and explanation", async ({page}) => {
  await search(page);
  await page.getByRole("button", {name: "Why this provider?"}).first().click();
  const panel = page.getByTestId("explanation").first();
  await expect(panel).toBeVisible();
  // Without a Gemini key the labelled fallback is expected; with one, the AI label.
  await expect(panel.getByText(/System summary \(AI explanation unavailable\)|AI-generated explanation, checked against evidence/).first()).toBeVisible();
  await panel.getByRole("button", {name: /^E\d+$/}).first().click();
  await expect(panel.getByText(/System result|Provider fact|Document passage/).first()).toBeVisible();
  await page.getByRole("link", {name: "Provider details"}).first().click();
  await page.waitForURL(/\/providers\//);
  await expect(page.getByRole("heading", {name: "Handling capabilities"})).toBeVisible();
  await expect(page.getByText("SRC-SYN-001").first()).toBeVisible();
});

test("C: submit request, see reference, admin status update", async ({page, request}) => {
  await search(page);
  await page.getByRole("link", {name: "Request contact"}).first().click();
  await page.waitForURL(/\/request\?/);
  await page.getByLabel("Name").fill("Test Requester");
  const submit = page.getByRole("button", {name: "Submit request"});
  await expect(submit).toBeDisabled();                       // consent required once contact is given
  await page.getByLabel(/I agree/).check();
  await submit.click();
  await page.waitForURL(/\/requests\/CM-/);
  await expect(page.getByText("Request submitted.")).toBeVisible();
  await expect(page.getByText(/not a booking|not a confirmed booking/).first()).toBeVisible();
  await expect(page.getByText("T…")).toBeVisible();          // contact masked
  const ref = page.url().split("/requests/")[1].split("?")[0];

  test.skip(!ADMIN, "ADMIN_TOKEN not set: admin transition not exercised");
  const h = {Authorization: `Bearer ${ADMIN}`};
  expect((await request.post(`${API}/api/v1/requests/${ref}/status`, {headers: h, data: {status: "UNDER_REVIEW"}})).ok()).toBeTruthy();
  const early = await request.post(`${API}/api/v1/requests/${ref}/status`, {headers: h, data: {status: "PROVIDER_ACCEPTED"}});
  expect(early.status()).toBe(422);                         // acceptance needs a recorded confirmation note
  expect((await request.post(`${API}/api/v1/requests/${ref}/status`, {headers: h,
    data: {status: "PROVIDER_ACCEPTED", note: "Dispatcher confirmed by phone (E2E test)"}})).ok()).toBeTruthy();
  await page.getByRole("button", {name: "Refresh"}).click();
  await expect(page.getByText("Provider accepted").first()).toBeVisible();
  await expect(page.getByText("Dispatcher confirmed by phone (E2E test)")).toBeVisible();
});

test("states: unknown run and unknown request", async ({page}) => {
  await page.goto("/results/does-not-exist");
  await expect(page.getByTestId("error")).toContainText("RUN_NOT_FOUND");
  await page.goto("/requests");
  await page.getByLabel("Request reference").fill("CM-ZZZZZZZZ");
  await page.getByRole("button", {name: "Check status"}).click();
  await expect(page.getByTestId("error")).toContainText("REQUEST_NOT_FOUND");
});
