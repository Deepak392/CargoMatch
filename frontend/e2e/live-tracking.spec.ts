import {expect, test} from "@playwright/test";

test.use({geolocation: {latitude: 13.03, longitude: 80.23, accuracy: 20}, permissions: ["geolocation"]});

test("driver shares a phone fix and the customer sees the next stop until sharing ends", async ({page, context}) => {
  const reference = "CM-ABCDEFGH";
  const driver = await context.newPage();
  const sessionId = "S".repeat(43);
  const offerId = "test-offer";
  const endsAt = new Date(Date.now() + 3600000).toISOString();
  let position: {lat: number; lng: number} | undefined;
  let stage: "pickup" | "delivery" | "delivered" = "pickup";

  await page.route(`**/api/v1/requests/${reference}`, route => route.fulfill({json: {
    reference, status: "PROVIDER_ACCEPTED", status_label: "Provider accepted", provider_id: "TEST",
    provider_outcome: "eligible", run_id: "run", contact: null, history: [], notes: [],
  }}));
  await page.route(`**/api/v1/requests/${reference}/tracking`, route => route.fulfill({json: position ? {
    stage, driver: position, pickup: {lat: 13.04, lng: 80.24}, delivery: {lat: 13.06, lng: 80.25},
    location_at: new Date().toISOString(), eta_seconds: stage === "pickup" ? 120 : 420,
  } : {stage}}));
  await driver.route("**/api/v1/driver/check-in", route => route.fulfill({json: {
    name: "Test driver", provider: "Test provider", expires_at: endsAt, available_until: endsAt, tracking_offer_id: offerId,
  }}));
  await driver.route("**/api/v1/driver/check-in/tracking/start", async route => {
    const fix = route.request().postDataJSON();
    expect(fix).toMatchObject({offer_id: offerId, lat: 13.03, lon: 80.23, accuracy_m: 20});
    position = {lat: fix.lat, lng: fix.lon};
    await route.fulfill({status: 201, json: {session_id: sessionId}});
  });
  await driver.route("**/api/v1/driver/check-in/tracking/update", async route => {
    const fix = route.request().postDataJSON();
    expect(fix).toMatchObject({offer_id: offerId, session_id: sessionId});
    position = {lat: fix.lat, lng: fix.lon};
    await route.fulfill({status: 204});
  });
  await driver.route("**/api/v1/driver/check-in/tracking/stop", async route => {
    expect(route.request().postDataJSON()).toEqual({offer_id: offerId, session_id: sessionId});
    position = undefined;
    await route.fulfill({status: 204});
  });

  await page.clock.install();
  await page.goto(`/requests/${reference}`);
  await expect(page.getByText("Location unavailable", {exact: true})).toBeVisible();
  await driver.goto(`/driver/check-in#${"T".repeat(43)}`);
  await expect(driver.getByRole("button", {name: "Share trip location"})).toBeVisible();
  expect(position).toBeUndefined();
  await driver.getByRole("button", {name: "Share trip location"}).click();
  await expect(driver.getByRole("status")).toContainText("Sharing live location");
  await page.clock.runFor(10000);
  await expect(page.getByText("About 2 min", {exact: true})).toBeVisible();
  await expect(page.getByLabel(/map of your shipment/i)).toBeVisible();

  await context.setGeolocation({latitude: 13.031, longitude: 80.231, accuracy: 20});
  await driver.bringToFront();
  await expect.poll(() => driver.evaluate(() => document.visibilityState)).toBe("visible");
  await driver.clock.runFor(11000);
  await expect.poll(() => position?.lat).toBe(13.031);
  stage = "delivery";
  await page.clock.runFor(10000);
  await expect(page.getByText("About 7 min", {exact: true})).toBeVisible();
  await driver.getByRole("button", {name: "Stop trip sharing"}).click();
  await expect(driver.getByRole("status")).toContainText("Trip sharing stopped");
  await page.clock.runFor(10000);
  await expect(page.getByText("Location unavailable", {exact: true})).toBeVisible();
  await expect(page.getByLabel(/map of your shipment/i)).toHaveCount(0);
  stage = "delivered";
  await page.clock.runFor(10000);
  await expect(page.getByRole("heading", {name: "Shipment delivered"})).toBeVisible();
});
