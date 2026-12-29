import { NextResponse, type NextRequest } from "next/server";

// Sends visitors without a session to the login page. This is only for convenience:
// the Python API checks the cookie itself on every request.
export function proxy(request: NextRequest) {
  if (!request.cookies.has("session")) return NextResponse.redirect(new URL("/login", request.url));
}

export const config = { matcher: ["/", "/upload", "/invoices/:path*"] };
