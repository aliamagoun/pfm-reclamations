import { NextResponse, type NextRequest } from "next/server";
import { SESSION_COOKIE, sessionSecret, verifySession } from "@/lib/session";

// Toutes les pages et routes exigent la session de démo, sauf la page de connexion.
// Contrôle « optimiste » : les route handlers du backend revérifient la session.
export async function proxy(request: NextRequest) {
  const secret = sessionSecret();
  const valid = secret !== null
    && await verifySession(secret, request.cookies.get(SESSION_COOKIE)?.value);
  if (valid) return NextResponse.next();
  if (request.nextUrl.pathname.startsWith("/api/")) {
    return NextResponse.json({ detail: "Session requise" }, { status: 401 });
  }
  const login = new URL("/login", request.url);
  login.searchParams.set("next", request.nextUrl.pathname);
  return NextResponse.redirect(login);
}

export const config = {
  matcher: ["/((?!login|api/login|_next/static|_next/image|favicon.ico).*)"],
};
