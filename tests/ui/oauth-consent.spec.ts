import { expect, test } from "@playwright/test";

test("missing authorization request gives a useful recovery instruction", async ({ page }) => {
  await page.goto("/oauth/consent");
  await expect(page.getByRole("alert").filter({ hasText: "Start the connection from Claude or ChatGPT" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeDisabled();
});

for (const approve of [true, false]) {
  test(`staff signs in and explicitly ${approve ? "approves" : "denies"} the assistant`, async ({ page }) => {
    await page.route("**/api/auth/config", (route) => route.fulfill({ json: { url: "https://fictional.supabase.co", publishableKey: "sb_publishable_fictional" } }));
    await page.route("**/api/auth/staff", (route) => route.fulfill({ json: { name: "Fictional Staff", permissions: ["enquiries:read", "enquiries:write"] } }));
    let decisions = 0;
    await page.route("https://fictional.supabase.co/**", async (route) => {
      const url = route.request().url();
      if (url.includes("/token?")) {
        const encoded = (value: object) => Buffer.from(JSON.stringify(value)).toString("base64url");
        const accessToken = `${encoded({ alg: "HS256" })}.${encoded({ sub: "fictional-staff", exp: Math.floor(Date.now() / 1000) + 3600 })}.fictional`;
        return route.fulfill({ json: { access_token: accessToken, refresh_token: "fictional-refresh", token_type: "bearer", expires_in: 3600, user: { id: "fictional-staff", aud: "authenticated", role: "authenticated", email: "staff@example.test", app_metadata: {}, user_metadata: {}, created_at: new Date().toISOString() } } });
      }
      if (url.endsWith("/consent")) {
        decisions += 1;
        expect(route.request().postDataJSON().action).toBe(approve ? "approve" : "deny");
        return route.fulfill({ json: { redirect_url: `https://assistant.example/callback?${approve ? "code=fictional-code" : "error=access_denied"}&state=fictional-state` } });
      }
      return route.fulfill({ json: { authorization_id: "fictional-request", client: { id: "fictional-client", name: "Fictional ChatGPT", uri: "", logo_uri: "" }, redirect_uri: "https://assistant.example/callback", scope: "openid email" } });
    });
    await page.route("https://assistant.example/**", (route) => route.fulfill({ body: "Fictional assistant callback" }));
    await page.goto("/oauth/consent?authorization_id=fictional-request");
    await page.getByLabel("Staff email").fill("staff@example.test");
    await page.getByLabel("Password", { exact: true }).fill("fictional-password");
    await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeEnabled();
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Allow Fictional ChatGPT to access Counsel Standard?" })).toBeVisible();
    expect(decisions).toBe(0);
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
    await page.screenshot({ path: `test-results/oauth-consent-${approve ? "approve" : "deny"}.png`, fullPage: true });
    await page.getByRole("button", { name: approve ? "Approve access" : "Deny access" }).click();
    await page.waitForURL("https://assistant.example/**");
    expect(decisions).toBe(1);
  });
}

test("an unconfigured sign-in service is explained without allowing submission", async ({ page }) => {
  await page.route("**/api/auth/config", (route) => route.fulfill({ status: 503, json: { detail: "Not configured" } }));
  await page.goto("/oauth/consent?authorization_id=fictional-request");
  await expect(page.getByRole("alert").filter({ hasText: "Staff sign-in is awaiting configuration" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeDisabled();
});
