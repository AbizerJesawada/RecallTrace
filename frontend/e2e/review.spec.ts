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
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations,
  ).toEqual([]);
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations,
  ).toEqual([]);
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
  const stale = await request.post("http://127.0.0.1:8001/memory-proposals", {
    data: {
      author: "e2e",
      change: {
        operation: "update",
        memory_id: "demo-clean-python",
        expected_version: version,
        content: "Project uses Python 3.11 (confirmed).",
        source: "e2e",
      },
      cases: [
        {
          task_id: "e2e-stale",
          question: "Can this project use NovaLib?",
          memories: [{ memory_id: "demo-clean-python", version }],
          expected_baseline: key,
          expected_candidate: key,
        },
      ],
    },
  });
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
  await page.route("**/api/memory-proposals?**", (route) => route.abort());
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
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations,
  ).toEqual([]);
});

test("human captures a regression and future proposals cannot omit it", async ({ page, request }) => {
  const base = "http://127.0.0.1:8001";
  const key = { status: "answered", answer: "Yes", author: "e2e", source: "synthetic version requirement" };
  const payload = (content: string, candidateAnswer = "Yes") => ({
    author: "e2e",
    change: {
      operation: "update",
      memory_id: "demo-harmful-python",
      expected_version: 1,
      content,
      source: "synthetic regression browser check",
    },
    cases: [
      {
        task_id: "browser-regression",
        question: "Can this project use NovaLib?",
        memories: [{ memory_id: "demo-harmful-python", version: 1 }],
        expected_baseline: key,
        expected_candidate: { ...key, answer: candidateAnswer },
      },
    ],
  });
  const olderResponse = await request.post(`${base}/memory-proposals`, { data: payload("Project uses Python 3.11.") });
  expect(olderResponse.status()).toBe(201);
  const older = await olderResponse.json();
  await page.goto("/");
  await page
    .getByRole("button", { name: /update · demo-harmful-python/ })
    .last()
    .click();
  const panel = page.getByRole("region", { name: "Failure to regression test" });
  await panel.getByRole("button", { name: "Capture regression test" }).click();
  await panel.getByLabel("Source task ID").selectOption("demo-harmful");
  await panel.getByLabel("Test name", { exact: true }).fill("Keep supported Python version");
  await panel.getByLabel("Regression reviewer").fill("e2e-human");
  await panel.getByLabel("Regression reason").fill("Confirmed the synthetic original version requirement.");
  await panel.getByLabel("Expected status").selectOption("answered");
  await expect(panel.getByLabel("Expected preservation answer")).toHaveValue("");
  await panel.getByLabel("Expected preservation answer").fill("Yes");
  await panel.getByLabel("Expected key source").fill("Synthetic NovaLib requirement");
  await expect(panel.getByRole("button", { name: "Save regression test" })).toBeDisabled();
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations,
  ).toEqual([]);
  await panel.getByRole("checkbox").check();
  await panel.getByRole("button", { name: "Save regression test" }).click();
  await expect(panel.getByRole("status").filter({ hasText: "Regression saved" })).toBeVisible();
  await expect(panel.getByText("Keep supported Python version", { exact: true })).toBeVisible();
  expect(
    (
      await request.post(`${base}/memory-proposals/${older.proposal_id}/approve`, {
        data: { reviewer: "e2e", reason: "Old previews must be invalidated" },
      })
    ).status(),
  ).toBe(409);
  // The caller's candidate key matches the bad answer, but the saved invariant must still fail.
  const harmfulResponse = await request.post(`${base}/memory-proposals`, {
    data: payload("Project uses Python 3.9.", "No"),
  });
  expect(harmfulResponse.status()).toBe(201);
  const harmful = await harmfulResponse.json();
  expect(harmful.snapshot.regressions).toHaveLength(1);
  expect(harmful.report.reports).toHaveLength(2);
  expect(harmful.report.review.status).toBe("harmful");
  expect(
    (
      await request.post(`${base}/memory-proposals/${harmful.proposal_id}/approve`, {
        data: { reviewer: "e2e", reason: "Cannot bypass saved invariant" },
      })
    ).status(),
  ).toBe(409);
  const cleanResponse = await request.post(`${base}/memory-proposals`, {
    data: payload("Project uses Python 3.11 (confirmed)."),
  });
  expect(cleanResponse.status()).toBe(201);
  const clean = await cleanResponse.json();
  expect(clean.report.review.status).toBe("ready_for_review");
  expect(clean.report.reports[1].candidate_matches_expected).toBe(true);
  expect((await request.get(`${base}/memories/demo-harmful-python`)).status()).toBe(200);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: "test-results/regression-captured-mobile.png", fullPage: true });
});

test("audited retirement and reactivation invalidate previews without erasing history", async ({ page, request }) => {
  const base = "http://127.0.0.1:8001";
  const key = { status: "answered", answer: "Yes", author: "e2e", source: "synthetic requirement" };
  const preview = async (content = "Project uses Python 3.11.", answer = "Yes") => {
    const response = await request.post(`${base}/memory-proposals`, {
      data: {
        author: "e2e",
        change: {
          operation: "update",
          memory_id: "demo-harmful-python",
          expected_version: 1,
          content,
          source: "synthetic lifecycle check",
        },
        cases: [
          {
            task_id: "lifecycle-browser",
            question: "Can this project use NovaLib?",
            memories: [{ memory_id: "demo-harmful-python", version: 1 }],
            expected_baseline: key,
            expected_candidate: { ...key, answer },
          },
        ],
      },
    });
    expect(response.status()).toBe(201);
    return response.json();
  };
  // Keep this test independent of the capture test above when run in isolation.
  const existing = await request.get(`${base}/regression-tests?memory_id=demo-harmful-python`);
  expect(existing.ok()).toBe(true);
  if ((await existing.json()).length === 0) {
    const sourceResponse = await request.post(`${base}/memory-proposals`, {
      data: {
        author: "e2e",
        change: {
          operation: "update",
          memory_id: "demo-harmful-python",
          expected_version: 1,
          content: "Project uses Python 3.9.",
          source: "synthetic lifecycle setup",
        },
        cases: [
          {
            task_id: "lifecycle-setup",
            question: "Can this project use NovaLib?",
            memories: [{ memory_id: "demo-harmful-python", version: 1 }],
            expected_baseline: key,
            expected_candidate: key,
          },
        ],
      },
    });
    expect(sourceResponse.status()).toBe(201);
    const source = await sourceResponse.json();
    const captureResponse = await request.post(`${base}/memory-proposals/${source.proposal_id}/regressions`, {
      data: {
        task_id: "lifecycle-setup",
        name: "Keep supported Python version",
        reviewer: "e2e",
        reason: "Confirmed the synthetic original version requirement.",
        expected: key,
        confirmed: true,
      },
    });
    expect(captureResponse.status()).toBe(201);
  }
  const beforeRetirement = await preview();
  await page.goto("/");
  await page
    .getByRole("button", { name: /update · demo-harmful-python/ })
    .last()
    .click();
  const lifecycle = page.getByRole("region", { name: "Lifecycle for Keep supported Python version" });
  await lifecycle.getByRole("button", { name: "Manage test / history" }).click();
  await lifecycle.getByLabel("Lifecycle action").selectOption("retire");
  await lifecycle.getByLabel("Lifecycle reviewer").fill("e2e-lifecycle-reviewer");
  await lifecycle.getByLabel("Lifecycle reason").fill("Temporarily retire the synthetic protection for review.");
  await expect(lifecycle.getByRole("button", { name: "Confirm retirement" })).toBeDisabled();
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations,
  ).toEqual([]);
  await lifecycle.getByRole("checkbox").check();
  await lifecycle.getByRole("button", { name: "Confirm retirement" }).click();
  await expect(lifecycle.getByText(/Status: retired · revision: 2/)).toBeVisible();
  expect(
    (
      await request.post(`${base}/memory-proposals/${beforeRetirement.proposal_id}/approve`, {
        data: { reviewer: "e2e", reason: "Stale active revision must not approve" },
      })
    ).status(),
  ).toBe(409);
  const whileRetired = await preview();
  expect(whileRetired.snapshot.regressions).toHaveLength(0);
  expect(whileRetired.snapshot.regression_registry[0].status).toBe("retired");
  expect(whileRetired.report.reports).toHaveLength(1);
  await lifecycle
    .getByLabel("Lifecycle reason")
    .fill("Reconfirmed the original synthetic requirement and current evidence.");
  await lifecycle.getByLabel("New expected status").selectOption("answered");
  await expect(lifecycle.getByLabel("New expected answer")).toHaveValue("");
  await lifecycle.getByLabel("New expected answer").fill("Yes");
  await lifecycle.getByLabel("New key source").fill("Reviewed synthetic NovaLib requirement");
  await lifecycle.getByRole("checkbox").check();
  await lifecycle.getByRole("button", { name: "Confirm reactivation" }).click();
  await expect(lifecycle.getByText(/Status: active · revision: 3/)).toBeVisible();
  await lifecycle.getByText("Immutable revision history (3)", { exact: true }).click();
  await expect(lifecycle.getByText(/Revision 1 · captured/)).toBeVisible();
  await expect(lifecycle.getByText(/Revision 2 · retired/)).toBeVisible();
  await expect(lifecycle.getByText(/Revision 3 · reconfirmed/)).toBeVisible();
  expect(
    (
      await request.post(`${base}/memory-proposals/${whileRetired.proposal_id}/approve`, {
        data: { reviewer: "e2e", reason: "Stale retired registry must not approve" },
      })
    ).status(),
  ).toBe(409);
  const harmful = await preview("Project uses Python 3.9.", "No");
  expect(harmful.report.review.status).toBe("harmful");
  expect(harmful.snapshot.regressions[0].revision).toBe(3);
  expect((await request.get(`${base}/memories/demo-harmful-python`)).ok()).toBe(true);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: "test-results/regression-lifecycle-mobile.png", fullPage: true });
});
