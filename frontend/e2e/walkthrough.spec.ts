import { test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";

test("record synthetic static walkthrough", async ({ browser }, testInfo) => {
  const temporaryVideoDirectory = testInfo.outputPath("video");
  await mkdir(temporaryVideoDirectory, { recursive: true });
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    recordVideo: { dir: temporaryVideoDirectory, size: { width: 1280, height: 800 } },
  });
  const page = await context.newPage();
  await page.goto("http://127.0.0.1:4173/");
  await page.waitForTimeout(2000);
  await page.getByRole("link", { name: "Explore a recorded example" }).click();
  await page.waitForTimeout(1300);
  await page.getByRole("button", { name: /A useful correction/ }).click();
  await page.waitForTimeout(1700);
  await page.getByRole("button", { name: /A missing answer key/ }).click();
  await page.waitForTimeout(1700);
  await page.getByRole("link", { name: "Memory lifecycle" }).click();
  await page.waitForTimeout(2200);
  await page.getByRole("link", { name: "Measurements" }).click();
  await page.waitForTimeout(2200);
  await page.getByRole("link", { name: "Limits" }).click();
  await page.waitForTimeout(2000);
  const video = page.video();
  await context.close();
  if (!video) throw new Error("Playwright video recording is unavailable");
  const destination = resolve("../docs/videos/showcase-walkthrough.webm");
  await mkdir(resolve("../docs/videos"), { recursive: true });
  await video.saveAs(destination);
});
