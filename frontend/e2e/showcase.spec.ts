import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { resolve } from "node:path";

test("recorded showcase is static, keyboard accessible, linked, and mobile-safe", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/showcase.html");
  await expect(
    page.getByRole("heading", { level: 1, name: /What breaks when an AI agent changes its memory/ }),
  ).toBeVisible();
  await expect(page.getByText(/RECORDED.*SYNTHETIC/)).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main")).toBeFocused();
  await expect(page.getByRole("button", { name: /A harmful rewrite/ })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: /A useful correction/ }).click();
  await expect(page.getByRole("button", { name: /A useful correction/ })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Human approval required")).toBeVisible();
  await page.getByRole("button", { name: /A missing answer key/ }).click();
  await expect(page.getByText("Correctness unknown", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Find the saved delivery fact" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Leave the expired offer out" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Keep the exception" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Notice the lost answer" })).toBeVisible();
  for (const href of await page
    .locator('a[href^="#"]')
    .evaluateAll((links) => links.map((link) => link.getAttribute("href")))) {
    expect(href).not.toBeNull();
    expect(await page.locator(href!).count()).toBe(1);
  }
  const showcaseOrigin = new URL(page.url()).origin;
  expect(requests.every((url) => new URL(url).origin === showcaseOrigin)).toBe(true);
  expect(requests.some((url) => url.includes("/api/") || url.includes("/decisions/"))).toBe(false);
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(axe.violations).toEqual([]);
  await page.screenshot({ path: resolve("../docs/screenshots/showcase-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("heading", { name: /A safe portfolio walkthrough/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: resolve("../docs/screenshots/showcase-mobile.png"), fullPage: true });
});
