// Requester journeys against the real-provider catalogue.
import {expect, test, type Page} from "@playwright/test";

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
  const ranked = await cards.count();
  if (ranked === 0) {
    await expect(page.getByRole("heading", {name: /Potential matches/})).toBeVisible();
    await expect(page.getByRole("heading", {name: "Grewal Transport Service"})).toBeVisible();
  }
  const boxes = page.getByRole("checkbox", {name: "Compare"});
  test.skip(await boxes.count() < 2, "Comparison requires two providers relevant to this shipment");
  await boxes.nth(0).check(); await boxes.nth(1).check();
  await page.getByRole("button", {name: "Compare", exact: true}).click();
  await page.waitForURL(/\/compare\?/);
  await expect(page.getByRole("heading", {name: "Compare providers"})).toBeVisible();
  await expect(page.getByRole("cell", {name: "Hard checks"})).toBeVisible();
  await page.getByRole("button", {name: "Explain the differences"}).click();
  await expect(page.getByTestId("explanation")).toBeVisible({timeout: 30_000});
});

test("B: inspect evidence and explanation", async ({page}) => {
  await search(page);
  await expect(page.getByRole("button", {name: "Why this provider?"}).first()).toBeVisible();
  await page.getByRole("button", {name: "Why this provider?"}).first().click();
  const panel = page.getByTestId("explanation").first();
  await expect(panel).toBeVisible({timeout: 30_000});
  // Without a Gemini key the labelled fallback is expected; with one, the AI label.
  await expect(panel.getByText(/System summary \(AI explanation unavailable\)|AI-generated explanation, checked against evidence/).first()).toBeVisible();
  await panel.getByRole("button", {name: /^E\d+$/}).first().click();
  await expect(panel.getByText(/System result|Provider fact|Document passage/).first()).toBeVisible();
  await page.getByRole("link", {name: "Provider details"}).first().click();
  await page.waitForURL(/\/providers\//);
  await expect(page.getByRole("heading", {name: "Handling capabilities"})).toBeVisible();
  await expect(page.getByText(/SRC-R-/).first()).toBeVisible();
});

test("states: unknown run and unknown request", async ({page}) => {
  await page.goto("/results/does-not-exist");
  await expect(page.getByTestId("error")).toContainText("RUN_NOT_FOUND");
  await page.goto("/requests");
  await page.getByLabel("Request reference").fill("CM-ZZZZZZZZ");
  await page.getByRole("button", {name: "Check status"}).click();
  await expect(page.getByTestId("error")).toContainText("REQUEST_NOT_FOUND");
});

test("website-listed providers can be browsed with their public sources", async ({page}) => {
  await page.goto("/");
  await page.getByRole("link", {name: "Providers", exact: true}).click();
  await expect(page.getByRole("heading", {name: "Provider directory"})).toBeVisible();
  await expect(page.getByText("Website-listed", {exact: true})).toHaveCount(12);
  await page.getByRole("searchbox", {name: "Search providers"}).fill("zz-no-provider");
  await expect(page.getByText("No providers match your search.")).toBeVisible();
  await page.getByRole("button", {name: "Clear search"}).click();
  await page.getByRole("searchbox", {name: "Search providers"}).fill("MoveNXT");
  await expect(page.getByText("1 of 12 providers", {exact: true})).toBeVisible();
  await page.getByRole("link", {name: "MoveNXT", exact: true}).click();
  await expect(page.getByRole("heading", {name: "MoveNXT", exact: true})).toBeVisible();
  await expect(page.getByRole("navigation", {name: "On this profile"})).toBeVisible();
  await expect(page.getByRole("link", {name: "Fine art relocation in Chennai", exact: true}).first())
    .toHaveAttribute("href", "https://www.movenxt.in/domestic-fine-art-mobility/chennai/");
  const evidenceResponse = page.waitForResponse(response => response.url().endsWith("/evidence") && response.ok());
  await page.getByRole("button", {name: "View provider evidence"}).click();
  await expect(page.getByText("Publicly listed", {exact: true})).toBeVisible({timeout: 30000});
  expect(await (await evidenceResponse).json()).not.toHaveProperty("model");
  await expect(page.getByText(/Excerpts selected by/)).toHaveCount(0);
  const excerpts = page.getByRole("region", {name: "Services and handling"});
  const citation = excerpts.getByText(/^Citation E\d+$/).first();
  await citation.click();
  await expect(excerpts.getByRole("link", {name: "Fine art relocation in Chennai", exact: true}))
    .toHaveAttribute("href", "https://www.movenxt.in/domestic-fine-art-mobility/chennai/");
  await page.getByRole("button", {name: "Hide provider evidence"}).click();
  await expect(excerpts).toBeHidden();
  await page.setViewportSize({width: 320, height: 760});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("home route search and coverage both open the direction-specific directory", async ({page}) => {
  await page.goto("/");
  await page.getByLabel("Pickup city").selectOption("chennai");
  await page.getByLabel("Delivery city").selectOption("bengaluru");
  const swap = page.getByRole("button", {name: "Swap pickup and delivery cities"});
  await swap.click();
  await expect(page.getByLabel("Pickup city")).toHaveValue("bengaluru");
  await expect(page.getByLabel("Delivery city")).toHaveValue("chennai");
  await swap.click();
  await page.getByRole("button", {name: "Find route providers"}).click();
  await expect(page.getByRole("heading", {name: "Chennai → Bengaluru", exact: true})).toBeVisible();

  await page.getByRole("navigation", {name: "Main", exact: true}).getByRole("link", {name: "Coverage"}).click();
  await page.getByRole("region", {name: "Pickup from Bengaluru"}).getByRole("link", {name: /Chennai/}).click();
  await expect(page.getByRole("heading", {name: "Bengaluru → Chennai", exact: true})).toBeVisible();
});

test("the mobile homepage keeps shipment search visible with reduced motion enabled", async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.emulateMedia({reducedMotion: "reduce"});
  await page.goto("/");
  const main = page.getByRole("main");
  expect(await main.getByRole("region", {name: /find the right carrier/i}).evaluate(el => el.getBoundingClientRect().left)).toBeGreaterThan(0);
  const action = main.getByRole("link", {name: "Start a shipment search", exact: true});
  await expect(action).toBeInViewport();
  await expect(action).toHaveCSS("min-height", "48px");
  await expect(main.locator("#home-truck-video")).toHaveJSProperty("paused", true);
  await expect(main.getByRole("link", {name: /try the tracking demo/i})).toHaveAttribute("href", "/requests/tracking-demo");
  const preview = main.getByRole("region", {name: "Sample shipment preview"});
  await preview.getByRole("button", {name: "Play preview"}).click();
  await expect(preview.getByRole("status")).toHaveText("Delivered");
  await expect(preview.locator(".home-tracking-traveler")).toHaveCSS("animation-name", "none");
  await action.click();
  await expect(page).toHaveURL(/\/ship$/);
});

test("the homepage responds to cursor movement while the intercity video plays without controls", async ({page}) => {
  await page.setViewportSize({width: 1440, height: 950});
  await page.emulateMedia({reducedMotion: "no-preference"});
  await page.goto("/");
  const hero = page.getByRole("region", {name: /find the right carrier/i});
  expect(await hero.evaluate(el => {
    const {left, right} = el.getBoundingClientRect();
    return Math.abs(left) < 1 && Math.abs(right - document.documentElement.clientWidth) < 1;
  })).toBe(true);
  const search = hero.getByRole("link", {name: "Start a shipment search"});
  const searchPosition = await search.boundingBox();

  await hero.hover({position: {x: 40, y: 40}});
  await expect(hero).toHaveAttribute("data-pointer-active", "");
  const firstPosition = await hero.evaluate(el => el.style.getPropertyValue("--pointer-x"));
  await hero.hover({position: {x: 180, y: 85}});
  await expect.poll(() => hero.evaluate(el => el.style.getPropertyValue("--pointer-x"))).not.toBe(firstPosition);
  expect(await search.boundingBox()).toEqual(searchPosition);

  const video = hero.locator("video");
  await expect(video).toHaveJSProperty("controls", false);
  await expect(video).toHaveJSProperty("loop", true);
  await expect(video).toHaveJSProperty("paused", false);
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.currentTime)).toBeGreaterThan(0);
  expect(await video.evaluate((el: HTMLVideoElement) => el.duration)).toBeGreaterThanOrEqual(15);
  await video.evaluate((el: HTMLVideoElement) => { el.currentTime = el.duration - 0.25; });
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.currentTime)).toBeLessThan(1);
  await expect(video).toHaveJSProperty("paused", false);
  await expect(hero.getByRole("button", {name: /^(play|pause) video$/i})).toHaveCount(0);
});

test("the homepage sample shipment plays, stops and resets without leaving the page", async ({page}) => {
  await page.emulateMedia({reducedMotion: "no-preference"});
  await page.goto("/");
  const preview = page.getByRole("region", {name: "Sample shipment preview"});
  const status = preview.getByRole("status");
  await expect(status).toHaveText("Ready at pickup");
  await preview.getByRole("button", {name: "Play preview"}).click();
  await expect(status).toHaveText("In transit");
  await expect(preview.locator(".home-tracking-traveler")).toHaveCSS("animation-name", "home-preview-travel");
  await preview.getByRole("button", {name: "Stop preview"}).click();
  await expect(status).toHaveText("Ready at pickup");
  await preview.getByRole("button", {name: "Play preview"}).click();
  await expect(status).toHaveText("Delivered");
  await preview.getByRole("button", {name: "Reset preview"}).click();
  await expect(status).toHaveText("Ready at pickup");
  await expect(page).toHaveURL(/\/$/);
});

test("About is accessible from the desktop and mobile navigation", async ({page}) => {
  await page.route("**/api/v1/auth/session", route => route.fulfill({
    json: {google_enabled: true, user: {name: "Test User", email: "test@example.test"}},
  }));
  await page.setViewportSize({width: 993, height: 850});
  await page.goto("/");
  const nav = page.getByRole("navigation", {name: "Main", exact: true});
  const about = nav.getByRole("link", {name: "About", exact: true});
  await expect(about).toBeInViewport();
  await expect(nav.getByRole("link", {name: "Dashboard", exact: true})).toBeVisible();
  expect(await nav.evaluate(element => {
    const links = Array.from(element.querySelectorAll(".wordmark, .site-links a"));
    return links.every((link, index) => index === 0 ||
      links[index - 1].getBoundingClientRect().right <= link.getBoundingClientRect().left);
  })).toBe(true);
  await about.click();
  await expect(page.getByRole("heading", {name: "About CargoMatch"})).toBeVisible();
  await expect(about).toHaveAttribute("aria-current", "page");
  const founder = page.getByRole("region", {name: "Deepak Kumar Patro"});
  await expect(founder.getByText("Founder & CTO")).toBeVisible();
  await expect(founder.getByRole("link", {name: /LinkedIn profile/})).toHaveAttribute("href", "https://www.linkedin.com/in/deepakkp1/");
  await expect(page.getByRole("heading", {name: "How CargoMatch compares with Porter"})).toBeVisible();

  await page.setViewportSize({width: 390, height: 844});
  await page.goto("/");
  await nav.getByRole("button", {name: "Menu", exact: true}).click();
  await about.click();
  await expect(page.getByRole("heading", {name: "About CargoMatch"})).toBeVisible();
  await expect(nav.getByRole("button", {name: "Menu", exact: true})).toHaveAttribute("aria-expanded", "false");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("mobile navigation restores focus and the footer opens live status", async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto("/");
  const nav = page.getByRole("navigation", {name: "Main", exact: true});
  const menu = nav.getByRole("button", {name: /menu/i});
  await expect(nav.getByRole("link", {name: "How it works"})).toBeHidden();
  await menu.click();
  await expect(menu).toHaveAttribute("aria-expanded", "true");
  await nav.getByRole("link", {name: "How it works"}).focus();
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await menu.click();
  await nav.getByRole("link", {name: "How it works"}).click();
  await expect(page.getByRole("heading", {name: "How CargoMatch works"})).toBeVisible();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await page.getByRole("contentinfo").getByRole("link", {name: "System status"}).click();
  await page.getByRole("button", {name: "Check services"}).click();
  await expect(page.getByText("Provider catalogue database")).toBeVisible();
});

test("intercity shipment shows the advertised providers for its direction", async ({page}) => {
  const text = "Move 1 veena from Chennai to Bangalore. 12 kg total. 145 x 48 x 30 cm.";
  await search(page, text);
  const listed = page.getByRole("region", {name: "Advertised providers for Chennai → Bengaluru"});
  await expect(listed.getByRole("link", {name: "Galaxy Couriers"})).toBeVisible();
  await expect(listed.getByRole("link", {name: "MoveNXT"})).toHaveCount(0);
  await listed.getByRole("link", {name: "Open route directory"}).click();
  await expect(page.getByRole("heading", {name: "Chennai → Bengaluru", exact: true})).toBeVisible();
  await expect(page.getByText("Website-listed", {exact: true})).toHaveCount(3);
  await page.getByRole("link", {name: "Clear route"}).click();
  await page.getByLabel("Pickup city").selectOption("bengaluru");
  await page.getByLabel("Delivery city").selectOption("chennai");
  await page.getByRole("button", {name: "Find route providers"}).click();
  await expect(page.getByRole("heading", {name: "Bengaluru → Chennai", exact: true})).toBeVisible();
  await expect(page.getByText("Website-listed", {exact: true})).toHaveCount(2);
  await expect(page.getByRole("link", {name: "Galaxy Couriers"})).toHaveCount(0);
});
