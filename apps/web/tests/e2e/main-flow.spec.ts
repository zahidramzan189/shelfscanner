import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const PASSWORD = "Str0ng-Passphrase!";
// Same value in every Playwright worker/project so later projects can sign in as this user.
const stamp = process.env.E2E_RUN_ID ?? "local";
const user = { name: "Ada Reader", username: `ada_${stamp}`, email: `ada_${stamp}@example.com` };

async function latestToken(page: Page, kind: "verify-email" | "reset-password") {
  const res = await page.request.get(`${API}/api/v1/_test/last-email`, { params: { to: user.email } });
  expect(res.ok()).toBeTruthy();
  const { text } = await res.json();
  return text.match(new RegExp(`/${kind}\\?token=([\\w-]+)`))![1] as string;
}

test.describe.serial("reader journey", () => {
  test("register, verify, onboard", async ({ page }) => {
    await page.goto("/register");
    await page.getByLabel("Full name").fill(user.name);
    await page.getByLabel("Username").fill(user.username);
    await page.getByLabel("Email").fill(user.email);
    await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await page.getByLabel("Confirm password").fill(PASSWORD);
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL(/\/onboarding/);

    await page.goto(`/verify-email?token=${await latestToken(page, "verify-email")}`);
    await expect(page.getByText("Email verified.")).toBeVisible();

    await page.goto("/onboarding");
    await page.getByRole("button", { name: "Science Fiction" }).click();
    await page.getByRole("button", { name: "Save and continue" }).click();
    await expect(page).toHaveURL(/\/dashboard/);
    await expect(page.getByRole("heading", { name: /Ada/ })).toBeVisible();
  });

  test("scan a book, confirm, see it in the library and recommendations", async ({ page }) => {
    await login(page);
    await page.goto("/scan");
    await page.getByLabel("Upload a book photo").setInputFiles(path.join(__dirname, "fixtures", "dune-photo.jpg"));
    await expect(page).toHaveURL(/\/scan\/[0-9a-f-]+$/, { timeout: 30_000 });
    await expect(page.getByRole("link", { name: "Dune", exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Yes, add to my library" }).click();
    await expect(page.getByText(/You confirmed this is/)).toBeVisible();

    await page.goto("/library");
    await expect(page.getByText("Dune", { exact: true }).first()).toBeVisible();

    await page.goto("/recommendations");
    await expect(page.getByRole("heading", { name: "Picked for you" })).toBeVisible();
    await expect(page.locator("li").filter({ hasText: /Matches your interest|Similar to books|author you like/ }).first()).toBeVisible();
  });

  test("password reset and logout", async ({ page }) => {
    await page.goto("/forgot-password");
    await page.getByLabel("Email").fill(user.email);
    await page.getByRole("button", { name: "Send reset link" }).click();
    await expect(page.getByText(/reset link is on its way/)).toBeVisible();
    await page.goto(`/reset-password?token=${await latestToken(page, "reset-password")}`);
    await page.getByLabel("New password", { exact: true }).fill("An0ther-Passphrase!");
    await page.getByLabel("Confirm new password").fill("An0ther-Passphrase!");
    await page.getByRole("button", { name: "Save new password" }).click();
    await expect(page).toHaveURL(/\/login\?reset=1/);
    await login(page, "An0ther-Passphrase!");
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login/);
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login/);
  });

  test("mobile navigation @mobile", async ({ page }) => {
    await login(page, "An0ther-Passphrase!");
    await expect(page.getByRole("navigation", { name: "Quick" })).toBeVisible();
    await page.getByRole("navigation", { name: "Quick" }).getByRole("link", { name: "Scan" }).click();
    await expect(page).toHaveURL(/\/scan$/);
  });
});

async function login(page: Page, password = PASSWORD) {
  await page.goto("/login");
  await page.getByLabel("Email or username").fill(user.username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
}
