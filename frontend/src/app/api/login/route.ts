import { NextResponse, type NextRequest } from "next/server";
import {
  SESSION_COOKIE, SESSION_TTL_S, checkPassword, createSession, sessionSecret,
} from "@/lib/session";

export async function POST(request: NextRequest) {
  const secret = sessionSecret();
  const expected = process.env.DEMO_PASSWORD ?? "";
  if (!secret || expected.length < 8) {
    return NextResponse.json(
      { detail: "Site mal configuré : SESSION_SECRET ou DEMO_PASSWORD manquant" }, { status: 500 });
  }
  const body = await request.json().catch(() => ({}));
  const password = typeof body.password === "string" ? body.password.slice(0, 200) : "";
  if (!(await checkPassword(secret, password, expected))) {
    await new Promise((resolve) => setTimeout(resolve, 800)); // freine les essais en série
    return NextResponse.json({ detail: "Mot de passe incorrect" }, { status: 401 });
  }
  const response = NextResponse.json({ ok: true });
  response.cookies.set(SESSION_COOKIE, await createSession(secret), {
    httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "strict",
    path: "/", maxAge: SESSION_TTL_S,
  });
  return response;
}
