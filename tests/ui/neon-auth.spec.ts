import { expect, test } from "@playwright/test";

test("signup verifies an email code before opening the fictional demo", async ({ page }) => {
  await page.route("**/api/auth/sign-up/email", async (route) => {
    expect(route.request().postDataJSON()).toMatchObject({
      name: "Demo User",
      email: "demo@example.test",
    });
    await route.fulfill({ json: { token: null, user: { id: "fictional-user" } } });
  });
  await page.route("**/api/auth/email-otp/verify-email", async (route) => {
    expect(route.request().postDataJSON()).toEqual({ email: "demo@example.test", otp: "123456" });
    await route.fulfill({ json: { status: true } });
  });
  await page.route("**/api/auth/sign-in/email", (route) =>
    route.fulfill({ json: { token: "fictional-session" } }),
  );
  await page.route("**/overview", (route) => route.fulfill({ body: "Fictional demo navigation" }));

  await page.goto("/create-account");
  await page.getByLabel("Full name").fill("Demo User");
  await page.getByLabel("Email address").fill("demo@example.test");
  await page.getByLabel("Password", { exact: true }).fill("fictional-passphrase");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Verify your email" })).toBeVisible();
  await page.getByLabel("Verification code").fill("123456");
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page).toHaveURL(/\/overview$/);
});

test("signed-out visitors cannot open the demo", async ({ page }) => {
  await page.goto("/demo");
  await expect(page).toHaveURL(/\/sign-in$/);
});

test("the Neon Auth catch-all handles session requests before the backend proxy", async ({ request }) => {
  const response = await request.get("/api/auth/get-session");
  expect(response.status()).toBe(503);
  expect(await response.json()).toEqual({ error: "Account access is unavailable." });
});
