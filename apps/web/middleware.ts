import { NextResponse, type NextRequest } from "next/server";

/**
 * UX-only redirect: sends visitors without a session cookie to /login before rendering private pages.
 * Real authorization happens on every API call server-side; this never grants access to anything.
 */
const PRIVATE = ["/dashboard", "/scan", "/books", "/discover", "/recommendations", "/search", "/library", "/collections",
  "/favorites", "/reading", "/history", "/assistant", "/notifications", "/profile", "/settings", "/onboarding", "/admin"];

export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  const hasSession = req.cookies.has("ss_csrf");
  if (PRIVATE.some((p) => pathname === p || pathname.startsWith(p + "/")) && !hasSession) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.search = `?next=${encodeURIComponent(pathname)}`;
    return NextResponse.redirect(url);
  }
  if ((pathname === "/login" || pathname === "/register") && hasSession) {
    return NextResponse.redirect(new URL("/dashboard", req.url));
  }
  return NextResponse.next();
}

export const config = { matcher: ["/((?!api|_next|favicon.ico|.*\\..*).*)"] };
