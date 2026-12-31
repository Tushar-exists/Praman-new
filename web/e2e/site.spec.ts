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

async function ask(page: Page, question: string) {
  await page.getByRole("textbox", { name: "Question" }).fill(question);
  await page.getByRole("button", { name: "Ask", exact: true }).click();
}

const PAGES = ["/", "/new", "/privacy", "/nowhere", ...["", "/ask", "/documents", "/graph", "/evals", "/versions", "/connect"].map((one) => `/app${one}`)];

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
