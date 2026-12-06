import { expect, test } from "@playwright/test";

test("today shows one mission and a proof card", async ({ page }) => {
  await page.goto("/#/");
  await expect(page.getByRole("heading", { name: /Today:/ })).toBeVisible();
  await expect(page.getByText("Today's loop")).toBeVisible();
  await expect(page.getByText("PROOF", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: /Start the loop/ })).toBeVisible();
});

test("dojo asks one question and accepts the goal in one sentence", async ({ page }) => {
  await page.goto("/#/practice");
  await page.getByRole("button", { name: /Start today's/ }).click();
  await expect(page.getByText("What should the function return or decide?")).toBeVisible();
  const answer = page.getByRole("textbox", { name: /What should the function return/ });
  await answer.fill("Find two prices whose sum is the budget and return their indices.");
  await page.getByRole("button", { name: "Check", exact: true }).click();
  await expect(page.getByText(/What stays true/)).toBeVisible();
});

test("review offers the mixed warm-up", async ({ page }) => {
  await page.goto("/#/review");
  await expect(page.getByText("Name the tool, not the problem")).toBeVisible();
  await expect(page.getByText("warm-up · which pattern?", { exact: false })).toBeVisible();
});

test("report drafts claims from the ledger", async ({ page }) => {
  await page.goto("/#/report");
  await expect(page.getByRole("button", { name: /Draft from evidence/ })).toBeVisible();
  await page.getByRole("button", { name: /Draft from evidence/ }).click();
  await expect(page.getByText("Mastery and claims")).toBeVisible();
  await expect(page.getByText("Request an export")).toBeVisible();
});

test("patterns list includes every topic with content", async ({ page }) => {
  await page.goto("/#/patterns");
  await expect(page.getByText("Learn the pattern, not the problem number")).toBeVisible();
  for (const name of ["Two pointers", "Sliding window", "Binary search", "Stacks"]) {
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }
});
