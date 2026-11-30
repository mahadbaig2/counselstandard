import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("workspace entry and auth pages have no serious or critical accessibility violations", async ({ page }) => {
  for (const path of ["/workspaces", "/sign-in", "/create-account"]) {
    await page.goto(path);
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    const seriousOrCritical = results.violations.filter((v) =>
      v.impact === "serious" || v.impact === "critical",
    );
    expect(seriousOrCritical, `${path} axe violations: ${JSON.stringify(seriousOrCritical)}`).toEqual([]);
  }
});
