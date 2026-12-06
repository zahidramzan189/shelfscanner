import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

vi.mock("next/navigation", () => {
  const push = vi.fn();
  return {
    useRouter: () => ({ push, replace: push, refresh: vi.fn(), back: vi.fn() }),
    usePathname: () => "/",
    useSearchParams: () => new URLSearchParams(),
    __push: push,
  };
});
