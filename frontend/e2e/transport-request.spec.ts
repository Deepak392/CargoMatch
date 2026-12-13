import {expect, test} from "@playwright/test";

const ADMIN = process.env.ADMIN_TOKEN || "";
const TEXT = "Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm. Shock protection required and anti-static packing preferred.";

// Browser traces can retain the admin token entered during this journey.
test.use({trace: "off"});

test("C: submit a request, update it in the admin screen, and see the new status", async ({page, context}) => {
  await page.goto(`/ship?text=${encodeURIComponent(TEXT)}`);
  await expect(page.getByText("Ready to search")).toBeVisible();
  await page.getByRole("button", {name: "Find providers"}).click();
  await page.waitForURL(/\/results\//);
  await expect(page.getByRole("heading", {name: /Eligible \(\d+\)/})).toBeVisible();
  test.skip(await page.getByTestId("ranked-provider").count() === 0, "Requires an eligible published provider");
  await page.getByRole("link", {name: "Request contact", exact: true}).first().click();
  await page.waitForURL(/\/request\?/);
  await page.getByLabel("Name").fill("Test Requester");
  const submit = page.getByRole("button", {name: "Submit request"});
  await expect(submit).toBeDisabled();                       // consent required once contact is given
  await page.getByLabel(/I agree/).check();
  await submit.click();
  await page.waitForURL(/\/requests\/CM-/);
  await expect(page.getByText("Request submitted.")).toBeVisible();
  await expect(page.getByText(/A booking requires separate confirmation/)).toBeVisible();
  await expect(page.getByText("T…")).toBeVisible();          // contact masked
  const ref = page.url().split("/requests/")[1].split("?")[0];

  test.skip(!ADMIN, "ADMIN_TOKEN not set: admin transition not exercised");
  const admin = await context.newPage();
  await admin.goto("/admin/requests");
  await expect(admin).toHaveURL(/\/admin\/login\?next=/);
  await admin.getByLabel("Admin token").fill("wrong-token");
  await admin.getByRole("button", {name: "Sign in to admin"}).click();
  await expect(admin.getByRole("alert").filter({hasText: "That admin token is incorrect."})).toBeVisible();
  await expect(admin.getByLabel("Request reference")).toHaveCount(0);
  await admin.getByLabel("Admin token").fill(ADMIN);
  await admin.getByRole("button", {name: "Sign in to admin"}).click();
  await expect(admin).toHaveURL(/\/admin\/requests$/);
  await admin.getByLabel("Request reference").fill(ref);
  await admin.getByRole("button", {name: "Look up request"}).click();
  const nextStatus = admin.getByLabel("Next status");
  const update = admin.getByRole("button", {name: "Update status"});
  await nextStatus.selectOption("UNDER_REVIEW");
  await update.click();
  await expect(admin.getByText(/Status updated to Under review/)).toBeVisible();
  await nextStatus.selectOption("PROVIDER_ACCEPTED");
  await expect(update).toBeDisabled();
  await admin.getByLabel("Evidence note (required)").fill("Dispatcher confirmed by phone (E2E test)");
  await update.click();
  await expect(admin.getByText("Status updated to Provider accepted.")).toBeVisible();
  await page.getByRole("button", {name: "Refresh"}).click();
  await expect(page.getByText("Provider accepted").first()).toBeVisible();
  await expect(page.getByText("Dispatcher confirmed by phone (E2E test)")).toBeVisible();
  await admin.getByRole("button", {name: "Sign out", exact: true}).click();
  await expect(admin).toHaveURL(/\/admin\/login$/);
});
