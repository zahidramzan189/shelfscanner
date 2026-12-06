import { describe, expect, it } from "vitest";
import { passwordChecks, passwordScore, percent } from "@/lib/format";
import { validateRegistration } from "@/features/auth/validation";
import { qs, ApiError } from "@/lib/api";

describe("password policy (mirrors the server)", () => {
  it("requires length, character variety and no username", () => {
    expect(passwordChecks("short").every((c) => c.ok)).toBe(false);
    expect(passwordChecks("Str0ng-Passphrase!").every((c) => c.ok)).toBe(true);
    expect(passwordChecks("Reader-Passw0rd!", "reader").every((c) => c.ok)).toBe(false);
  });
  it("scores weak and strong passwords", () => {
    expect(passwordScore("")).toBe(0);
    expect(passwordScore("password123")).toBeLessThan(2);
    expect(passwordScore("Correct-Horse-Battery-9")).toBe(4);
  });
});

describe("registration validation", () => {
  const ok = { full_name: "Ada Reader", username: "ada_r", email: "ada@example.com", password: "Str0ng-Passphrase!", confirm_password: "Str0ng-Passphrase!", accept_terms: true };
  it("accepts a valid form", () => expect(validateRegistration(ok)).toEqual({}));
  it("flags each invalid field", () => {
    const e = validateRegistration({ full_name: "A", username: "a b", email: "nope", password: "x", confirm_password: "y", accept_terms: false });
    expect(Object.keys(e).sort()).toEqual(["accept_terms", "confirm_password", "email", "full_name", "password", "username"]);
  });
});

describe("api helpers", () => {
  it("builds query strings and skips empty values", () => {
    expect(qs({ a: 1, b: "", c: undefined, d: "x y" })).toBe("?a=1&d=x+y");
    expect(qs({})).toBe("");
  });
  it("maps validation details to field errors", () => {
    const e = new ApiError(422, "validation_error", "Invalid", [{ field: "email", message: "Value error, bad email" }]);
    expect(e.fieldErrors()).toEqual({ email: "bad email" });
  });
  it("formats percentages", () => {
    expect(percent(0.756)).toBe("76%");
    expect(percent(null)).toBe("—");
  });
});
