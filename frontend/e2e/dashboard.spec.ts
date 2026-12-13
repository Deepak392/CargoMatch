import {expect, test} from "@playwright/test";

test("dashboard offers Google sign-in, admin login and a guest path", async ({page}) => {
  await page.route("**/api/v1/auth/session", route => route.fulfill({
    json: {google_enabled: true, user: null},
  }));
  await page.goto("/");
  await page.getByRole("navigation", {name: "Main", exact: true}).getByRole("link", {name: "Sign in"}).click();
  await expect(page.getByRole("heading", {name: "Sign in to CargoMatch"})).toBeVisible();
  await expect(page.getByRole("link", {name: "Sign in with Google"})).toHaveAttribute("href", /\/api\/v1\/auth\/google\/start$/);
  await expect(page.getByRole("main").getByRole("link", {name: "Log in as admin"})).toHaveAttribute("href", "/admin/login");
  await page.getByRole("link", {name: "Browse providers as a guest"}).click();
  await expect(page.getByRole("heading", {name: "Provider directory"})).toBeVisible();
});

test("the main navigation opens admin login on desktop and mobile", async ({page}) => {
  const nav = page.getByRole("navigation", {name: "Main", exact: true});
  await page.setViewportSize({width: 1000, height: 800});
  await page.goto("/");
  const login = nav.getByRole("link", {name: "Log in as admin"});
  await expect(login).toBeInViewport();
  expect(await nav.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true);
  for (const label of ["Track request", "Sign in"]) {
    await expect(nav.getByRole("link", {name: label, exact: true})).toHaveCSS("white-space", "nowrap");
  }
  await login.click();
  await expect(page.getByRole("heading", {name: "Admin sign-in"})).toBeVisible();
  await expect(page.getByRole("heading", {name: "Dispatch workspace"})).toBeVisible();
  await page.getByRole("link", {name: "Back to CargoMatch"}).click();
  await page.setViewportSize({width: 320, height: 720});
  await nav.getByRole("button", {name: "Menu", exact: true}).click();
  await expect(login).toBeVisible();
  await login.click();
  await expect(page.getByRole("heading", {name: "Admin sign-in"})).toBeVisible();
  await expect(page.getByRole("button", {name: "Sign in to admin"})).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const token = page.getByLabel("Admin token", {exact: true});
  await expect(token).toHaveAttribute("type", "password");
  await page.getByRole("button", {name: "Show token"}).click();
  await expect(token).toHaveAttribute("type", "text");
  await page.getByRole("button", {name: "Hide token"}).click();
  await expect(token).toHaveAttribute("type", "password");
  await page.getByRole("link", {name: "Back to CargoMatch"}).click();
  await expect(nav.getByRole("button", {name: "Menu", exact: true})).toHaveAttribute("aria-expanded", "false");
});

test("signed-in dashboard shows recent activity and updates after sign-out", async ({page}) => {
  let signedIn = true;
  await page.route("**/api/v1/auth/session", route => route.fulfill({
    json: {google_enabled: true, user: signedIn ? {name: "Test User", email: "test@example.com"} : null},
  }));
  await page.route("**/api/v1/dashboard", route => route.fulfill({json: {
    searches: [{shipment_id: "shipment", run_id: "run", cargo: "servers", pickup: "Chennai", delivery: "Mumbai",
      created_at: "2026-12-10T12:00:00Z"}],
    requests: [{reference: "CM-ABCDEFGH", provider_name: "Example provider", status: "SUBMITTED",
      status_label: "Submitted", updated_at: "2026-12-10T12:00:00Z"}],
  }}));
  await page.route("**/api/v1/auth/sign-out", async route => {
    signedIn = false;
    await route.fulfill({status: 204});
  });
  await page.setViewportSize({width: 390, height: 844});
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", {name: "My dashboard"})).toBeVisible();
  await expect(page.getByText("test@example.com")).toBeVisible();
  await expect(page.getByRole("link", {name: "View results"})).toHaveAttribute("href", "/results/run");
  await expect(page.getByRole("link", {name: "CM-ABCDEFGH"})).toHaveAttribute("href", "/requests/CM-ABCDEFGH");
  await expect(page.getByText("Submitted", {exact: true})).toBeVisible();
  await page.getByRole("button", {name: "Sign out"}).click();
  await expect(page.getByRole("link", {name: "Sign in with Google"})).toBeVisible();
  await expect(page.getByText("test@example.com")).toBeHidden();
});

test("a signed-in user can enable, test and disable browser notifications", async ({page}) => {
  await page.addInitScript(() => {
    const endpoint = "https://fcm.googleapis.com/fcm/send/practice";
    const subscription = {endpoint, toJSON: () => ({endpoint, keys: {auth: "test", p256dh: "test"}}),
      unsubscribe: async () => true};
    let registered = false;
    const worker = {pushManager: {getSubscription: async () => registered ? subscription : null, subscribe: async () => {
      registered = true;
      return subscription;
    }}};
    Object.defineProperty(navigator, "serviceWorker", {value: {register: async () => worker, ready: Promise.resolve(worker)}});
    Object.defineProperty(Notification, "requestPermission", {value: async () => "granted"});
  });
  await page.route("**/api/v1/auth/session", route => route.fulfill({
    json: {google_enabled: true, user: {name: "Test User", email: "test@example.com"}},
  }));
  await page.route("**/api/v1/dashboard", route => route.fulfill({json: {requests: [], searches: []}}));
  await page.route("**/api/v1/dashboard/push", route => route.fulfill({json: {public_key: "BA", registered: []}}));
  const actions: string[] = [];
  await page.route("**/api/v1/dashboard/push/*", async route => {
    expect(route.request().postDataJSON().endpoint).toBe("https://fcm.googleapis.com/fcm/send/practice");
    actions.push(new URL(route.request().url()).pathname.split("/").at(-1)!);
    await route.fulfill({status: 204});
  });
  await page.goto("/dashboard");
  const options = page.getByRole("region", {name: "Browser notifications"});
  await options.getByRole("button", {name: "Enable notifications"}).click();
  await expect(options.getByRole("status")).toHaveText("Shipment alerts are enabled on this device.");
  await options.getByRole("button", {name: "Send test notification"}).click();
  await expect(options.getByRole("status")).toHaveText("Test notification sent.");
  await options.getByRole("button", {name: "Turn off notifications"}).click();
  await expect(options.getByRole("status")).toHaveText("Shipment alerts are off on this device.");
  expect(actions).toEqual(["subscribe", "test", "unsubscribe"]);
});
