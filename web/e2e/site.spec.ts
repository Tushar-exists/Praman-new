import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const TOWER = {
  name: "tower.md",
  mimeType: "text/markdown",
  buffer: Buffer.from("# Tokyo Tower\n\nTokyo Tower was finished in 1958. It is a tower in Tokyo.\n"),
};

/** What a stranger does first: a key, a document, a question, other settings, and back again. */
test("from a new key to an answer, and through the versions", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Create a key" }).first().click();
  await page.getByRole("textbox").fill("Towers");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Your key is ready" })).toBeVisible();
  await page.getByRole("button", { name: "Add documents" }).click();

  await page.locator("input[type=file]").setInputFiles(TOWER);
  await page.getByRole("link", { name: "Ask it something" }).click();
  await ask(page, "When was the Tokyo Tower finished?");
  await expect(page.locator("article mark").first()).toHaveText("1958");
  await expect(page.locator("article")).toContainText("Reranking");
  await ask(page, "Where can I buy a bicycle?");
  await expect(page.getByRole("status")).toContainText("couldn't find this");

  await page.goto("/app/versions");
  await page.getByRole("button", { name: "Change settings" }).click();
  await page.getByRole("switch", { name: "Reranking" }).click();
  await page.getByRole("button", { name: "Save as a new version" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: "Version 2" })).toBeVisible();
  await page.getByRole("button", { name: "Use this version" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: "Version 1" })).toContainText("In use");
});

/** The switch needs headings, and then the search really runs. */
test("outline search works only with headings", async ({ page }) => {
  await page.goto("/new");
  await page.getByRole("textbox").fill("Headings");
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Add documents" }).click();
  const files = page.locator("input[type=file]");
  const outline = page.getByRole("switch", { name: "Outline search" });
  await files.setInputFiles({ name: "plain.txt", mimeType: "text/plain", buffer: Buffer.from("Nothing above this line.") });
  await expect(page.getByText("plain.txt: 1 passage")).toBeVisible();
  await page.goto("/app/versions");
  await page.getByRole("button", { name: "Change settings" }).click();
  await expect(outline).toBeDisabled();
  await expect(page.getByText("No document has headings")).toBeVisible();

  await page.goto("/app/documents");
  await files.setInputFiles(TOWER);
  await expect(page.getByText("tower.md: 1 passage")).toBeVisible();
  await page.goto("/app/versions");
  await page.getByRole("button", { name: "Change settings" }).click();
  await outline.click();
  await page.getByRole("button", { name: "Save as a new version" }).click();
  await expect(page.getByText("Outline search on")).toBeVisible();
  await page.goto("/app/ask");
  await ask(page, "When was the Tokyo Tower finished?");
  await expect(page.locator("article")).toContainText("Outline search");
});

test("the link that is printed for a folder opens its project", async ({ page }) => {
  await page.goto("/new#pk_sample");
  await expect(page.getByRole("textbox", { name: "Key" })).toHaveValue("pk_sample");
  await page.getByRole("button", { name: "Open project" }).click();
  await expect(page).toHaveURL(/\/app\/ask$/);
});

/** It has to catch the wrong number. */
test("a draft with a wrong quote is caught", async ({ page }) => {
  await page.goto("/app/check");
  const draft = page.getByRole("textbox", { name: "Draft" });
  await page.getByRole("button", { name: "Check the quotes" }).click();
  const result = page.getByRole("region", { name: "Result" });
  await expect(result).toContainText("3 of 5 quotes need a look");
  await expect(result).toContainText("You wrote 1.84, the document says 1.48");
  await expect(result).toContainText("Left out: 38-year-old");
  await expect(result).toContainText("Not found in these files");
  await draft.fill('It lasts "up to 2 hours and 40 minutes".');
  await expect(result).toBeHidden();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(result).toContainText("The quote stands in your documents");
});

test("the clip on the home page can be stopped, and stays stopped", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("heading", { name: "Switches that really switch" }).scrollIntoViewIfNeeded();
  const clip = page.locator("video");
  await clip.scrollIntoViewIfNeeded();
  await page.getByRole("button", { name: "Pause the clip" }).click();
  await page.evaluate(() => scrollTo(0, 0));
  await clip.scrollIntoViewIfNeeded();
  await expect(page.getByRole("button", { name: "Play the clip" })).toBeVisible();
  expect(await clip.evaluate((video: HTMLVideoElement) => video.paused)).toBe(true);
});

async function ask(page: Page, question: string) {
  await page.getByRole("textbox", { name: "Question" }).fill(question);
  await page.getByRole("button", { name: "Ask", exact: true }).click();
}

const PAGES = ["/", "/new", "/privacy", "/nowhere", ...["", "/check", "/ask", "/documents", "/graph", "/evals", "/versions", "/connect"].map((one) => `/app${one}`)];

/** Every page, on the sample project: readable by a screen reader, no wider than the screen, and
 * without an error in the browser. The last one also shows when the security headers block us. */
for (const path of PAGES) {
  test(`the page ${path} is sound`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(path);
    await expect(page.getByRole("heading").first()).toBeVisible();
    await page.waitForLoadState("networkidle");

    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(violations.map(({ id, nodes }) => `${id}: ${nodes.map((node) => node.target).join(" | ")}`)).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    expect(errors).toEqual([]);
  });
}
