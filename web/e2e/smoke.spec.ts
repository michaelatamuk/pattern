import { expect, test } from "@playwright/test";

test("today shows one mission, three steps and progress", async ({ page }) => {
  await page.goto("/#/");
  await expect(page.getByRole("heading", { name: /Today:/ })).toBeVisible();
  await expect(page.getByText("Three small steps")).toBeVisible();
  await expect(page.getByText("Your progress so far")).toBeVisible();
  await expect(page.getByRole("button", { name: /Start today's practice/ })).toBeVisible();
});

test("dojo starts with a multiple-choice goal and a concrete check", async ({ page }) => {
  await page.goto("/#/practice");
  await page.getByRole("button", { name: /Pair sum in a sorted shelf/ }).click();
  await expect(page.getByText("What should the function give back?")).toBeVisible();
  await page.getByRole("button", { name: "The positions of the two prices", exact: true }).click();
  await expect(page.getByText("2 + 15 = 17 and the budget is 9")).toBeVisible();
  await page.getByRole("button", { name: "Too big", exact: true }).click();
  await expect(page.getByText(/Which number should we drop/)).toBeVisible();
});

test("a full dojo session ends in recorded evidence", async ({ page }) => {
  await page.goto("/#/practice");
  await page.getByRole("button", { name: /Pair sum in a sorted shelf/ }).click();

  await expect(page.getByText("What should the function give back?")).toBeVisible();
  await page.getByRole("button", { name: "The positions of the two prices", exact: true }).click();

  await expect(page.getByText("2 + 15 = 17 and the budget is 9")).toBeVisible();
  await page.getByRole("button", { name: "Too big", exact: true }).click();

  await expect(page.getByText(/Which number should we drop/)).toBeVisible();
  await page.getByRole("button", { name: /Drop right \(15\)/ }).click();

  await expect(page.getByRole("button", { name: /Run tests/ })).toBeVisible();
  const editor = page.getByLabel("Code editor");
  await editor.fill(`def pair_sum_sorted(prices, target):
    lo, hi = 0, len(prices) - 1
    while lo < hi:
        total = prices[lo] + prices[hi]
        if total == target:
            return [lo, hi]
        if total < target:
            lo += 1
        else:
            hi -= 1
    return []
`);
  await page.getByRole("button", { name: /Run tests/ }).click();
  await expect(page.getByText(/6\/6 passing/)).toBeVisible();

  await page.getByRole("button", { name: /Finish the proof step/ }).click();
  const proof = page.getByPlaceholder(/One line/);
  await proof.nth(0).fill("The sum is too large, so discard the right end.");
  await proof.nth(1).fill("O(n) time and O(1) space.");
  await proof.nth(2).fill("empty input");
  await page.getByRole("button", { name: "Record proof" }).click();

  await expect(page.getByText("Proof recorded")).toBeVisible();
  await expect(page.getByText(/next review in/)).toBeVisible();
});

test("review offers the mixed warm-up", async ({ page }) => {
  await page.goto("/#/review");
  await expect(page.getByText("Name the tool, not the problem")).toBeVisible();
  await expect(page.getByText("warm-up · which pattern?", { exact: false })).toBeVisible();
});

test("report drafts claims and gates the export behind approval", async ({ page }) => {
  await page.goto("/#/report");
  await page.getByRole("button", { name: /Draft from evidence/ }).click();
  await expect(page.getByText("Levels and claims")).toBeVisible();
  await expect(page.getByText("Request an export")).toBeVisible();
  await page.getByRole("button", { name: /Request export approval/ }).click();
  await expect(page.getByText("Export mastery report")).toBeVisible();
  await page.getByRole("button", { name: /Approve exact payload/ }).click();
  await page.getByRole("button", { name: /Execute once/ }).click();
  await expect(page.getByText(/Executed:/).first()).toBeVisible();
});

test("mock interview scores the transcript and records evidence", async ({ page }) => {
  await page.goto("/#/mock");
  await page.getByRole("button", { name: /Start mock/ }).click();
  await expect(page.getByText(/read from your answers/i)).toBeVisible();
  const box = page.getByPlaceholder(/Think aloud/);
  await box.fill(
    "The input is a sorted list and I return two indices. The invariant is the window. " +
      "O(n) time and O(1) space. Edge cases: empty input, duplicates. " +
      "Alternative: a hash map with O(n) memory.",
  );
  await page.getByRole("button", { name: /Send/ }).click();
  await expect(page.getByText(/the invariant is the window/i)).toBeVisible();
  await page.getByRole("button", { name: /Finish and record feedback/ }).click();
  await expect(page.getByText("What the answers showed")).toBeVisible();
  await expect(page.getByText(/evidence recorded/)).toBeVisible();
});

test("patterns list includes every topic with content", async ({ page }) => {
  await page.goto("/#/patterns");
  await expect(page.getByText("Learn the pattern, not the problem number")).toBeVisible();
  for (const name of ["Two pointers", "Sliding window", "Binary search", "Stacks"]) {
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }
});
