import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const profile = {
  id: "fictional-auth-user",
  name: "Fictional Staff",
  email: "staff@example.test",
  role_id: "role-intake",
  role_name: "Intake & BD",
  permissions: ["enquiries:read"],
  is_active: true,
  status: "ready",
  timezone: "Asia/Karachi",
  onboarding_complete: true,
  version: 1,
};

test("unauthenticated visitors are sent to sign in", async ({ page }) => {
  await page.goto("/profile");
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(
    page.getByRole("heading", { name: "Welcome back" }),
  ).toBeVisible();
});

test("sign in persists a session, profile is protected and sign out clears access", async ({
  page,
}) => {
  await page.route("**/api/auth/config", (r) =>
    r.fulfill({
      json: {
        url: "https://fictional.supabase.co",
        publishableKey: "sb_publishable_fictional",
      },
    }),
  );
  await page.route("**/api/profile", (r) => r.fulfill({ json: profile }));
  await page.route("https://fictional.supabase.co/**", (r) => {
    if (r.request().url().includes("/logout"))
      return r.fulfill({ status: 204 });
    const enc = (x: object) =>
      Buffer.from(JSON.stringify(x)).toString("base64url");
    return r.fulfill({
      json: {
        access_token: `${enc({ alg: "HS256" })}.${enc({ sub: profile.id, exp: Math.floor(Date.now() / 1000) + 3600 })}.fictional`,
        refresh_token: "fictional-refresh",
        token_type: "bearer",
        expires_in: 3600,
        user: {
          id: profile.id,
          email: profile.email,
          aud: "authenticated",
          role: "authenticated",
          app_metadata: {},
          user_metadata: {},
          created_at: new Date().toISOString(),
        },
      },
    });
  });
  await page.route("**/api/me", (r) => r.fulfill({ json: profile }));
  await page.route("**/api/enquiries?**", (r) => r.fulfill({ json: [] }));
  await page.route("**/api/users", (r) => r.fulfill({ json: [] }));
  await page.route("**/api/services", (r) => r.fulfill({ json: [] }));
  await page.goto("/sign-in");
  await page.getByLabel("Email address").fill(profile.email);
  await page
    .getByLabel("Password", { exact: true })
    .fill("fictional-password-123");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("http://127.0.0.1:3100/");
  await page
    .getByRole("link", { name: "Staff & profile", exact: true })
    .click();
  await expect(page.getByLabel("Full name", { exact: true })).toHaveValue(
    profile.name,
  );
  await expect(
    page.getByRole("heading", { name: "User management", exact: true }),
  ).toHaveCount(0);
  await page.reload();
  await expect(page.getByLabel("Full name", { exact: true })).toHaveValue(
    profile.name,
  );
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
  await page.goto("/profile");
  await expect(page).toHaveURL(/\/sign-in$/);
});

test("onboarding completes the profile before CRM access", async ({ page }) => {
  await page.addInitScript(() =>
    localStorage.setItem("counsel-test-user", "usr-test-staff-001"),
  );
  let complete = false;
  await page.route("**/api/profile", async (r) => {
    if (r.request().method() === "PATCH") {
      expect(r.request().postDataJSON().name).toBe("Fictional Onboarded Staff");
      complete = true;
    }
    await r.fulfill({
      json: {
        ...profile,
        id: "usr-test-staff-001",
        onboarding_complete: complete,
      },
    });
  });
  await page.goto("/");
  await expect(page).toHaveURL(/\/onboarding$/);
  await page
    .getByLabel("Full name", { exact: true })
    .fill("Fictional Onboarded Staff");
  await page
    .getByLabel("New password", { exact: true })
    .fill("fictional-new-password-123");
  await page.getByLabel("Confirm password").fill("fictional-new-password-123");
  await page.getByRole("button", { name: "Complete setup" }).click();
  await expect(page).toHaveURL("http://127.0.0.1:3100/");
  expect(complete).toBeTruthy();
});

test("invalid setup links explain recovery", async ({ page }) => {
  await page.goto("/onboarding#error=access_denied");
  await expect(
    page.getByRole("alert").filter({ hasText: "invalid or expired" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Return to sign in" }),
  ).toBeVisible();
});

test("management can add a user from profile and see the activation outcome", async ({
  page,
}) => {
  await page.addInitScript(() =>
    localStorage.setItem("counsel-test-user", "usr-test-manager-001"),
  );
  let added = false;
  await page.route(
    "**/api/admin/users/reset-user/password-reset",
    async (r) => {
      expect(r.request().method()).toBe("POST");
      await r.fulfill({
        json: {
          user_id: "reset-user",
          delivery: "link_ready",
          activation_url: "https://fictional.supabase.co/reset",
        },
      });
    },
  );
  await page.route("**/api/admin/users", async (r) => {
    if (r.request().method() === "POST") {
      expect(r.request().postDataJSON()).toMatchObject({
        name: "Fictional Recruit",
        email: "recruit@example.test",
        role_id: "role-intake",
      });
      expect(r.request().headers()["idempotency-key"]).toBeTruthy();
      added = true;
      return r.fulfill({
        status: 201,
        json: {
          user_id: "new-recruit",
          delivery: "link_ready",
          activation_url: "https://fictional.supabase.co/activate",
        },
      });
    }
    return r.fulfill({
      json: [
        {
          ...profile,
          id: "reset-user",
          name: "Fictional Existing Staff",
        },
        ...(added
          ? [
              {
                ...profile,
                id: "new-recruit",
                name: "Fictional Recruit",
                email: "recruit@example.test",
                onboarding_complete: false,
              },
            ]
          : []),
      ],
    });
  });
  await page.goto("/profile");
  await page.getByLabel("New user full name").fill("Fictional Recruit");
  await page.getByLabel("New user email").fill("recruit@example.test");
  await page.getByLabel("New user role").selectOption("role-intake");
  await page.getByRole("button", { name: "Add user", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Account ready — share the setup link" }),
  ).toBeVisible();
  await expect(
    page.getByText("Awaiting onboarding", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Resend invitation" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Send password reset" }).click();
  await expect(
    page.getByRole("heading", { name: "Share the password reset link" }),
  ).toBeVisible();
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 900 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    const results = await new AxeBuilder({ page }).analyze();
    expect(
      results.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical",
      ),
    ).toEqual([]);
    await page.screenshot({
      path: `test-results/profile-${width}.png`,
      fullPage: true,
    });
  }
});
