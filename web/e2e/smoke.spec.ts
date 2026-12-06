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

test("a full dojo session ends in recorded evidence", async ({ page }) => {
  await page.goto("/#/practice");
  await page.getByRole("button", { name: /Start today's/ }).click();
  await expect(page.getByText("What should the function return or decide?")).toBeVisible();

  await page.getByRole("textbox", { name: /What should the function return/ }).fill(
    "Find two prices whose sum is the budget and return their indices.",
  );
  await page.getByRole("button", { name: "Check", exact: true }).click();

  await expect(page.getByText(/What stays true/)).toBeVisible();
  await page.getByRole("button", { name: /If the sum is too small/ }).click();

  await expect(page.getByText(/Which marker moves/)).toBeVisible();
  await page.getByRole("button", { name: /Move hi/ }).click();

  // The code stage must replace the dojo card once only the proof step remains.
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
  const proof = page.getByPlaceholder("One line…");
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
  await expect(page.getByText("Mastery and claims")).toBeVisible();
  await expect(page.getByText("Request an export")).toBeVisible();
  await page.getByRole("button", { name: /Request export approval/ }).click();
  await expect(page.getByText("Export mastery report")).toBeVisible();
  await page.getByRole("button", { name: /Approve exact payload/ }).click();
  await page.getByRole("button", { name: /Execute once/ }).click();
  await expect(page.getByText(/Executed:/).first()).toBeVisible();
});

test("patterns list includes every topic with content", async ({ page }) => {
  await page.goto("/#/patterns");
  await expect(page.getByText("Learn the pattern, not the problem number")).toBeVisible();
  for (const name of ["Two pointers", "Sliding window", "Binary search", "Stacks"]) {
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }
});
