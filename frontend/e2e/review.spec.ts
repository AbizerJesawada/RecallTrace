import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("keyboard navigation, queue, history, synthetic label, and WCAG scan", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main")).toBeFocused();
  await expect(page.getByText("LOCAL · SYNTHETIC DATA ONLY")).toBeVisible();
  await expect(page.getByText(/3 proposals on this page/)).toBeVisible();
  await page.getByRole("button", { name: "Memory explorer" }).click();
  await page.getByRole("button", { name: /demo-clean-python/ }).click();
  await expect(page.getByRole("heading", { name: /Memory history/ })).toBeVisible();
  await page.screenshot({ path: "test-results/review-desktop.png", fullPage: true });
  const scan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(scan.violations).toEqual([]);
});

test("real API approval, feedback, rollback and version history", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /update · demo-clean-python/ }).click();
  await expect(page.getByRole("heading", { name: /update · demo-clean-python/ })).toBeVisible();
  expect((await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations).toEqual([]);
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  expect((await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations).toEqual([]);
  await page.screenshot({ path: "test-results/review-confirmation.png", fullPage: true });
  await page.getByRole("textbox", { name: "Reviewer" }).fill("e2e-human");
  await page.getByLabel("Feedback category").selectOption("correctness");
  await page.getByRole("textbox", { name: "Reason / correction comment" }).fill("Verified fixture");
  await page.getByRole("checkbox", { name: /reviewed the saved evidence/ }).check();
  await page.getByRole("button", { name: "Confirm approve" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Decision recorded: approved" })).toBeVisible();
  await expect(page.getByText("[correctness] Verified fixture")).toBeVisible();
  await page.getByRole("button", { name: "Roll back" }).click();
  await page.getByRole("textbox", { name: "Reviewer" }).fill("e2e-human");
  await page.getByRole("textbox", { name: "Reason / correction comment" }).fill("Restore synthetic fixture");
  await page.getByRole("checkbox", { name: /reviewed the saved evidence/ }).check();
  await page.getByRole("button", { name: "Confirm rollback" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Decision recorded: rolled back" })).toBeVisible();
  await page.getByRole("button", { name: "Memory explorer" }).click();
  await page.getByRole("button", { name: /demo-clean-python/ }).click();
  await expect(page.getByRole("heading", { name: "Version 3 · update" })).toBeVisible();
});

test("server gate blocks harmful, inconclusive and stale proposals", async ({ page, request }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /demo-harmful-python/ }).click();
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toBeDisabled();
  const harmful = await request.get("http://127.0.0.1:8001/memory-proposals?status=pending");
  const proposals = await harmful.json();
  const target = proposals.find((value: any) => value.snapshot.input.change.memory_id === "demo-harmful-python");
  const refused = await request.post(`http://127.0.0.1:8001/memory-proposals/${target.proposal_id}/approve`, {
    data: { reviewer: "test", reason: "Try bypassing UI" },
  });
  expect(refused.status()).toBe(409);
  await page.getByLabel("Proposal status").selectOption("");
  await page.getByRole("button", { name: /demo-unknown-python/ }).click();
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toBeDisabled();
  // A clean saved preview becomes stale when an active version changes afterward.
  const current = await request.get("http://127.0.0.1:8001/memories/demo-clean-python");
  const version = (await current.json()).version as number;
  const key = { status: "answered", answer: "Yes", author: "e2e", source: "synthetic key" };
  const stale = await request.post("http://127.0.0.1:8001/memory-proposals", { data: {
    author: "e2e", change: { operation: "update", memory_id: "demo-clean-python",
      expected_version: version, content: "Project uses Python 3.11 (confirmed).", source: "e2e" },
    cases: [{ task_id: "e2e-stale", question: "Can this project use NovaLib?",
      memories: [{ memory_id: "demo-clean-python", version }],
      expected_baseline: key, expected_candidate: key }],
  } });
  expect(stale.status()).toBe(201);
  const staleId = (await stale.json()).proposal_id;
  const changed = await request.put("http://127.0.0.1:8001/memories/demo-clean-python", {
    data: { content: "Project uses Python 3.11 after a later edit.", source: "e2e admin fixture" },
  });
  expect(changed.status()).toBe(200);
  const staleDecision = await request.post(`http://127.0.0.1:8001/memory-proposals/${staleId}/approve`, {
    data: { reviewer: "e2e", reason: "Stale preview must fail" },
  });
  expect(staleDecision.status()).toBe(409);
});

test("API outage presents recoverable error; mobile layout has no horizontal overflow", async ({ page }) => {
  await page.route("**/api/memory-proposals?**", route => route.abort());
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("Failed to fetch");
  await page.unroute("**/api/memory-proposals?**");
  await page.getByRole("button", { name: "Refresh lists" }).click();
  await expect(page.getByText(/proposals on this page/)).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: "test-results/review-mobile.png", fullPage: true });
  await page.getByRole("button", { name: "Agent workspace" }).click();
  await expect(page.getByRole("heading", { name: "Bounded memory agent" })).toBeVisible();
  expect((await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations).toEqual([]);
});
