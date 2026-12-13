import {expect, test} from "@playwright/test";

test.use({geolocation: {latitude: 13.03, longitude: 80.23, accuracy: 20}, permissions: ["geolocation"]});

test("practice check-in never sends a location to dispatch", async ({page}) => {
  const checkInRequests: string[] = [];
  page.on("request", request => {
    if (new URL(request.url()).pathname.startsWith("/api/v1/driver/check-in")) {
      checkInRequests.push(request.method());
    }
  });

  await page.goto("/driver/check-in?practice=1#name=Practice%20driver");
  await expect(page.getByRole("heading", {name: "Practice driver check-in"})).toBeVisible();
  const button = page.getByRole("button", {name: "Test location and check in"});
  await expect(button).toBeDisabled();
  await page.getByRole("checkbox").check();
  await button.click();
  await expect(page.getByRole("status")).toContainText("Practice check-in complete");
  await page.getByRole("button", {name: "End check-in"}).click();
  await expect(page.getByRole("status")).toContainText("Practice check-in ended");
  expect(checkInRequests).toEqual([]);
});
