import {expect, test} from "@playwright/test";

test("sample tracking advances to delivery without sending driver updates", async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.route("https://tiles.openfreemap.org/**", route => route.abort());
  const writes: string[] = [];
  const tileRequests: string[] = [];
  page.on("request", request => {
    if (request.method() !== "GET" && new URL(request.url()).pathname.startsWith("/api/v1/")) writes.push(request.url());
    if (new URL(request.url()).hostname === "tile.openstreetmap.org") tileRequests.push(request.url());
  });
  await page.goto("/requests");
  await page.getByRole("link", {name: "Try the shipment tracking demo"}).click();
  await expect(page.getByRole("heading", {name: "Track your shipment"})).toBeVisible();
  await expect(page.getByText("About 5 min")).toBeVisible();
  await expect(page.getByText("Sample driver", {exact: true})).toBeVisible();
  const map = page.getByLabel("Route map of the sample shipment");
  await expect(map.locator("path[stroke-dasharray]")).toBeVisible();
  await expect(page.getByText("Street map unavailable. Showing the sample route.")).toBeVisible({timeout: 15000});
  await expect(map.locator(".leaflet-tile")).toHaveCount(0);
  await page.clock.install();
  await page.getByRole("button", {name: "Start demo"}).click();
  await page.clock.runFor(13 * 850);
  await expect(page.getByRole("heading", {name: "At pickup"})).toBeVisible();
  await page.clock.runFor(4 * 850);
  await expect(page.getByText("Estimated time to delivery")).toBeVisible();
  await page.clock.runFor(19 * 850);
  await expect(page.getByRole("heading", {name: "Delivered"})).toBeVisible();
  await expect(page.getByText("Sample driver", {exact: true})).toBeHidden();
  expect(writes).toEqual([]);
  expect(tileRequests).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
});
