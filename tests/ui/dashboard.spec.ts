import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("counsel-test-user", "usr-test-manager-001"));
});

test("Stitch dashboard and supervised inbox show real states on desktop and mobile", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Management dashboard" })).toBeVisible();
  await expect(page.locator(".executive-card")).toHaveCount(4);
  await expect(page.locator(".executive-card").first().locator("strong")).not.toHaveText("—");
  await page.screenshot({ path: "test-results/management-1440.png", fullPage: true });
  await page.getByRole("button", { name: "Live data", exact: true }).click();
  await expect(page.getByRole("button", { name: "Live data", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.screenshot({ path: "test-results/management-390.png", fullPage: true });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.route("**/api/agent-control/conversations", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify([
    { id: "synthetic-thread", contact_name: "Synthetic Inbox Contact", display_id: "TEST-ENQ-INBOX", status: "open", stage: "new", next_action: "Review the test enquiry", updated_at: "2026-10-17T04:00:00Z" },
  ]) }));
  await page.route("**/api/agent-control/conversations/synthetic-thread/messages", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify([
    { id: "synthetic-message", direction: "inbound", body: "Synthetic enquiry for the inbox test.", state: "received", created_at: "2026-10-17T04:00:00Z" },
  ]) }));
  await page.getByRole("button", { name: "WhatsApp inbox", exact: true }).click();
  await expect(page.getByRole("log")).toContainText("Synthetic enquiry for the inbox test.");
  await expect(page.locator(".conversation-context")).toContainText("Review the test enquiry");
  await page.screenshot({ path: "test-results/whatsapp-1440.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.screenshot({ path: "test-results/whatsapp-390.png", fullPage: true });
});
import AxeBuilder from "@axe-core/playwright";

test("intake, record update and audit history use the persistent backend", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "New enquiry", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "New enquiry", exact: true }).click();
  const name = `Fictional Browser Client ${Date.now()}`;
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Requested service").selectOption("CONSULT-01");
  await page
    .getByLabel("Original client request")
    .fill("Fictional browser test: request an initial consultation.");
  await page
    .getByRole("button", { name: "Create enquiry", exact: true })
    .click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible({ timeout: 20_000 });
  await page
    .getByLabel("Accountable next step")
    .fill("Review the fictional documents tomorrow");
  await page.getByRole("button", { name: "Save next action" }).click();
  await expect(page.getByLabel("Accountable next step")).toHaveValue(
    "Review the fictional documents tomorrow",
  );
  await expect(
    page.getByText("Updated by staff", { exact: false }).first(),
  ).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Intake queue", exact: true }).click();
  await page.getByLabel("Search enquiries").fill(name);
  await expect(page.getByText(name, { exact: true })).toBeVisible();
});

test("restricted pilot user sees records but cannot perform write actions", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "AI connections", exact: true })
    .click();
  await page
    .getByLabel("Fictional workspace user")
    .selectOption("usr-test-restricted-001");
  await page.getByRole("button", { name: "Intake queue", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "New enquiry", exact: true }),
  ).toHaveCount(0);
  await page
    .getByRole("button", { name: "Open TEST-ENQ-0001", exact: true })
    .click();
  await expect(page.getByLabel("Accountable next step")).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Assign owner", exact: true }),
  ).toBeDisabled();
});

test("service errors and empty results are distinct, and retry retains filters", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Intake queue", exact: true }).click();
  await page
    .getByLabel("Search enquiries")
    .fill("no-such-fictional-record-9000000");
  await expect(
    page.getByRole("heading", { name: "No matching enquiries" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await page.route("**/api/enquiries?**", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Service unavailable for this test" }),
    }),
  );
  await page.getByRole("button", { name: "Refresh workspace" }).click();
  await expect(
    page
      .getByRole("alert")
      .filter({ hasText: "Service unavailable for this test" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Enquiries unavailable" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "No matching enquiries" }),
  ).toHaveCount(0);
});

test("enquiry dashboard keeps technical pilot events in grouped operations view", async ({ page }) => {
  await page.route("**/api/metrics/intake**", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ cohort: "test", counts: { total: route.request().url().includes("is_test") ? 5 : 0 }, rates: {} }),
  }));
  await page.route("**/api/integrations/queue", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ events: [
      { id: "a", provider: "asana", resource_id: "123", state: "review", attempts: 1, last_error: "Task is not a verified synthetic intake-form submission" },
      { id: "b", provider: "asana", resource_id: "123", state: "review", attempts: 1, last_error: "Task is not a verified synthetic intake-form submission" },
    ], jobs: [] }),
  }));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Management dashboard" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Integration attention" })).toHaveCount(0);
  await page.getByRole("button", { name: "Agent control", exact: true }).click();
  await expect(page.getByRole("heading", { name: "No live enquiries yet" })).toBeVisible();
  await expect(page.getByText("Pilot test enquiries: 5.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "No integration problems need attention" })).toBeVisible();
  await page.getByText("1 excluded pilot task").click();
  await expect(page.getByText("Task 123 · 2 events")).toBeVisible();
  await expect(page.getByRole("button", { name: /Retry/ })).toHaveCount(0);
  await page.screenshot({ path: "test-results/operations-1440.png", fullPage: true });
});

test("brand fonts load and rendered screens have no serious accessibility violations", async ({
  page,
}) => {
  test.setTimeout(90_000);
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "New enquiry", exact: true }),
  ).toBeEnabled();
  await page.evaluate(() => document.fonts.ready);
  const fonts = await page.evaluate(() => {
    const heading = document.querySelector("h1")!;
    return {
      title: getComputedStyle(heading).fontFamily,
      body: getComputedStyle(document.body).fontFamily,
      loaded: [...document.fonts]
        .filter((f) => f.status === "loaded")
        .map((f) => f.family),
      background: getComputedStyle(document.body).backgroundColor,
    };
  });
  expect(fonts.title.toLowerCase()).toContain("newsreader");
  expect(fonts.body.toLowerCase()).toContain("inter");
  expect(
    fonts.loaded.some((f) => f.toLowerCase().includes("newsreader")),
  ).toBeTruthy();
  expect(
    fonts.loaded.some((f) => f.toLowerCase().includes("inter")),
  ).toBeTruthy();
  expect(fonts.background).toBe("rgb(251, 249, 244)");
  for (const [view, heading] of [["Dashboard", "Management dashboard"], ["Intake queue", "Unified intake queue"], ["Contacts", "Contacts"], ["Agent control", "Agent control & operations"], ["WhatsApp inbox", "WhatsApp inbox"], ["AI connections", "AI connections"]] as const) {
    await page.getByRole("button", { name: view, exact: true }).click();
    await expect(
      page.getByRole("heading", { name: heading, exact: true }),
    ).toBeVisible();
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(results.violations).toEqual([]);
  }
  await page.getByRole("button", { name: "View enquiries" }).click();
  await page.getByRole("button", { name: "New enquiry", exact: true }).click();
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(results.violations).toEqual([]);
});

test("responsive shell works at all specified widths and preserves keyboard navigation", async ({
  page,
}) => {
  for (const width of [1440, 1280, 1024, 768, 390]) {
    await page.setViewportSize({ width, height: 1000 });
    await page.goto("/");
    await page.getByRole("button", { name: "View intake queue", exact: false }).click();
    await expect(
      page.getByRole("heading", { name: "Unified intake queue", exact: true }),
    ).toBeVisible();
    await expect(page.locator("tbody .record-link").first()).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    await page.screenshot({
      path: `test-results/enquiries-${width}.png`,
      fullPage: true,
    });
    await page.locator("tbody .record-link").first().click();
    await expect(page.locator("#record-title")).toBeVisible();
    await page.screenshot({ path: `test-results/detail-before-check-${width}.png`, fullPage: true });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    await page.screenshot({
      path: `test-results/detail-${width}.png`,
      fullPage: true,
    });
    await page
      .getByRole("button", { name: "Close record", exact: true })
      .click();
    await page
      .getByRole("button", { name: "New enquiry", exact: true })
      .click();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    await page.screenshot({
      path: `test-results/intake-${width}.png`,
      fullPage: true,
    });
    await page.getByRole("button", { name: "Back to enquiries" }).click();
    if (width < 1024) {
      await page.getByRole("button", { name: "Open navigation" }).click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).not.toBeVisible();
      await expect(
        page.getByRole("button", { name: "Open navigation" }),
      ).toBeFocused();
    }
  }
});

test("a failed intake preserves input and reuses its retry key", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "New enquiry", exact: true }).click();
  const name = `Fictional Retry Client ${Date.now()}`;
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Requested service").selectOption("CONSULT-01");
  await page
    .getByLabel("Original client request")
    .fill("Fictional retry request.");
  const keys: string[] = [];
  await page.route("**/api/enquiries", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length === 1) {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({ detail: "Temporary save failure" }),
      });
    } else await route.continue();
  });
  await page
    .getByRole("button", { name: "Create enquiry", exact: true })
    .click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Temporary save failure" }),
  ).toBeVisible();
  await expect(page.getByLabel("Full name")).toHaveValue(name);
  await expect(page.getByLabel("Original client request")).toHaveValue(
    "Fictional retry request.",
  );
  await page
    .getByRole("button", { name: "Create enquiry", exact: true })
    .click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  expect(keys.length).toBe(2);
  expect(keys[0]).toBeTruthy();
  expect(keys[1]).toBe(keys[0]);
});


test("inbox messages do not wait for slow statistics", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Management dashboard" })).toBeVisible();
  let release!: () => void;
  const blocked = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/agent-control/overview", async (route) => { await blocked; await route.fulfill({ contentType: "application/json", body: "{}" }); });
  await page.route("**/api/agent-control/conversations", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify([{ id: "fast-thread", contact_name: "Fast contact", status: "open", updated_at: "2026-10-17T04:00:00Z" }]) }));
  await page.route("**/api/agent-control/conversations/fast-thread/messages", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify([{ id: "fast-message", direction: "inbound", body: "Visible before statistics finish", state: "received", created_at: "2026-10-17T04:00:00Z" }]) }));
  try {
    await page.getByRole("button", { name: "WhatsApp inbox", exact: true }).click();
    await expect(page.getByRole("log")).toContainText("Visible before statistics finish", { timeout: 3000 });
  } finally { release(); }
});

test("WhatsApp inbox supports search, takeover, draft recovery and mobile navigation", async ({ page }) => {
  const threads = [{ id: "chat-a", contact_name: "Pilot Alice", status: "open", unread_count: 2, updated_at: "2026-10-17T04:00:00Z", next_action: "Review enquiry" },
    { id: "chat-b", contact_name: "Pilot Bob", status: "open", unread_count: 0, updated_at: "2026-10-17T03:00:00Z" }];
  await page.route("**/api/agent-control/conversations", (r) => r.fulfill({ json: threads }));
  await page.route("**/api/agent-control/conversations/*/messages", (r) => r.fulfill({ json: [{ id: "m1", direction: "inbound", body: "Hello from the pilot", state: "received", created_at: "2026-10-17T04:00:00Z" }] }));
  await page.route("**/api/agent-control/conversations/*/read", (r) => r.fulfill({ json: { read: true } }));
  await page.route("**/api/agent-control/conversations/chat-a/handoff", (r) => {
    Object.assign(threads[0], { status: "human", assigned_user_id: "usr-test-manager-001" });
    return r.fulfill({ json: { status: "human" } });
  });
  const keys: string[] = [];
  await page.route("**/api/agent-control/conversations/chat-a/reply", (r) => {
    keys.push(r.request().postDataJSON().request_id);
    return r.fulfill(keys.length === 1 ? { status: 503, json: { detail: "Temporary failure" } } : { json: { id: "out1", state: "approved" } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "WhatsApp inbox", exact: true }).click();
  await expect(page.getByRole("log")).toContainText("Hello from the pilot");
  await expect(page.getByRole("textbox", { name: "Message", exact: true })).toBeDisabled();
  await page.getByLabel("Search chats").fill("Bob");
  await expect(page.locator(".wa-chat")).toHaveCount(1);
  await page.getByLabel("Search chats").fill("");
  await page.getByRole("button", { name: "Take over conversation" }).click();
  await page.getByRole("textbox", { name: "Message", exact: true }).fill("A reviewed staff reply");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.locator(".wa-error")).toContainText("Temporary failure");
  await expect(page.getByRole("textbox", { name: "Message", exact: true })).toHaveValue("A reviewed staff reply");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "Message", exact: true })).toHaveValue("");
  expect(keys).toHaveLength(2); expect(keys[0]).toEqual(keys[1]);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator(".wa-chat").first().click();
  await expect(page.getByRole("log")).toBeVisible();
  await page.getByRole("button", { name: "Back to chats" }).click();
  await expect(page.getByLabel("Search chats")).toBeVisible();
});

test("chat offers approval and guarded delivery retry in place", async ({ page }) => {
  const messages = [{ id: "failed-send", direction: "outbound", body: "Hello from assistant", state: "review", created_at: "2026-10-17T04:00:00Z" }];
  let approvals = [{ id: "draft-one", conversation_id: "review-chat", draft: "A reviewed reply", kind: "external_message", requested_at: "2026-10-17T04:00:00Z" }];
  await page.route("**/api/agent-control/conversations", r => r.fulfill({ json: [{ id: "review-chat", contact_name: "Review contact", status: "open", updated_at: "2026-10-17T04:00:00Z" }] }));
  await page.route("**/api/agent-control/conversations/review-chat/messages", r => r.fulfill({ json: messages }));
  await page.route("**/api/agent-control/approvals", r => r.fulfill({ json: approvals }));
  await page.route("**/api/agent-control/approvals/draft-one/decision", r => {
    expect(r.request().postDataJSON()).toEqual({ approved: true }); approvals = [];
    return r.fulfill({ json: { state: "approved" } });
  });
  await page.route("**/api/agent-control/conversations/review-chat/messages/failed-send/retry", r => {
    expect(r.request().postDataJSON()).toEqual({ confirm_uncertain: true }); messages[0].state = "approved";
    return r.fulfill({ json: { state: "approved" } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "WhatsApp inbox", exact: true }).click();
  await page.getByRole("log").getByRole("button", { name: "Approve & send", exact: true }).click();
  await expect(page.getByRole("button", { name: "Approve & send", exact: true })).toHaveCount(0);
  await page.getByRole("log").getByRole("button", { name: "Retry send", exact: true }).click();
  await expect(page.getByRole("log")).toContainText("may send a duplicate");
  await page.getByRole("button", { name: "I checked — retry send" }).click();
  await expect(page.getByRole("log")).toContainText("Queued");
});

test("lead record embeds WhatsApp with takeover, sending and incoming updates", async ({ page }) => {
  await page.route("**/api/enquiries?**", async route => {
    const response = await route.fetch();
    const value = await response.json();
    await route.fulfill({ response, json: value.map((record: Record<string, unknown>) => ({ ...record, source_channel: "whatsapp" })) });
  });
  await page.route("**/api/enquiries/*", async route => {
    const response = await route.fetch();
    const value = await response.json();
    if (value.id && value.original_request) value.source_channel = "whatsapp";
    await route.fulfill({ response, json: value });
  });
  const thread = { id: "progress-chat", contact_name: "Test lead", status: "open", assigned_user_id: "", stage: "contact_in_progress", next_action: "Collect refusal letter and confirm fee", updated_at: "2026-10-17T07:00:00Z" };
  const messages = [{ id: "progress-message", direction: "inbound", body: "How much do you charge?", state: "received", created_at: "2026-10-17T07:00:00Z" }];
  await page.route("**/api/agent-control/enquiries/*/conversation", route => route.fulfill({ json: thread }));
  await page.route("**/api/agent-control/approvals", route => route.fulfill({ json: [] }));
  await page.route("**/api/agent-control/conversations/progress-chat/messages", route => route.fulfill({ json: messages }));
  await page.route("**/api/agent-control/conversations/progress-chat/read", route => route.fulfill({ json: {} }));
  await page.route("**/api/agent-control/conversations/progress-chat/handoff", route => {
    Object.assign(thread, { status: "human", assigned_user_id: "usr-test-manager-001" });
    return route.fulfill({ json: thread });
  });
  await page.route("**/api/agent-control/conversations/progress-chat/release", route => {
    thread.status = "open";
    return route.fulfill({ json: thread });
  });
  await page.route("**/api/agent-control/conversations/progress-chat/reply", route => {
    const payload = route.request().postDataJSON();
    expect(payload.request_id).toBeTruthy();
    messages.push({ id: "staff-message", direction: "outbound", body: payload.body, state: "delivered", created_at: "2026-10-17T07:01:00Z" });
    return route.fulfill({ json: {} });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Intake queue", exact: true }).click();
  await page.getByRole("button", { name: "Open TEST-ENQ-0001", exact: true }).click();
  const chat = page.getByRole("region", { name: "WhatsApp conversations" });
  await expect(chat.getByRole("log")).toContainText("How much do you charge?");
  await expect(chat.getByRole("textbox", { name: "Message", exact: true })).toBeDisabled();
  await expect(chat.getByRole("heading", { name: "Chats", exact: true })).toHaveCount(0);
  await chat.getByRole("button", { name: "Take over conversation" }).click();
  await chat.getByRole("textbox", { name: "Message", exact: true }).fill("Please share the refusal date.");
  await chat.getByRole("button", { name: "Send message" }).click();
  await expect(chat.getByRole("log")).toContainText("Please share the refusal date.");
  messages.push({ id: "new-inbound", direction: "inbound", body: "It arrived yesterday.", state: "received", created_at: "2026-10-17T07:02:00Z" });
  await expect(chat.getByRole("log")).toContainText("It arrived yesterday.", { timeout: 10000 });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(chat.getByRole("textbox", { name: "Message", exact: true })).toBeVisible();
  await expect(chat.getByRole("log")).toBeVisible();
  await chat.getByRole("button", { name: "Return to assistant" }).click();
  await expect(chat.getByRole("textbox", { name: "Message", exact: true })).toBeDisabled();
  await page.screenshot({ path: "test-results/enquiry-whatsapp-mobile.png", fullPage: true });
});


test("settings lists the signed-in staff member's fictional firm", async ({ page }) => {
  await page.goto("/settings");
  const memberships = page.getByRole("region", { name: "Firm memberships" });
  await expect(memberships.getByRole("listitem")).toHaveText("the connected firm (Test Staging)");
});
