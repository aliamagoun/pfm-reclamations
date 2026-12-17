import { NextResponse, type NextRequest } from "next/server";
import { SESSION_COOKIE, sessionSecret, verifySession } from "@/lib/session";

// Passerelle vers l'API FastAPI : seul endroit où la clé d'API est utilisée.
// Liste blanche des chemins autorisés, par méthode.
const ID = "[CR]-[A-Za-z0-9-]{1,40}";
const ALLOWED: Record<"GET" | "POST", RegExp[]> = {
  GET: [/^queue$/, /^taxonomy$/, /^kpi$/, /^signals$/, /^map$/, /^audit$/,
    new RegExp(`^complaints/${ID}$`)],
  POST: [/^complaints$/, new RegExp(`^complaints/${ID}/review$`)],
};
const MAX_BODY = 64 * 1024;

async function forward(request: NextRequest, method: "GET" | "POST", segments: string[]) {
  const secret = sessionSecret();
  if (!secret || !(await verifySession(secret, request.cookies.get(SESSION_COOKIE)?.value))) {
    return NextResponse.json({ detail: "Session requise" }, { status: 401 });
  }
  const path = segments.join("/");
  if (!ALLOWED[method].some((pattern) => pattern.test(path))) {
    return NextResponse.json({ detail: "Chemin non autorisé" }, { status: 404 });
  }
  if (method === "POST") {
    // Défense CSRF en plus du cookie SameSite=Strict : l'appel doit venir de ce site.
    const origin = request.headers.get("origin");
    if (!origin || new URL(origin).host !== request.headers.get("host")) {
      return NextResponse.json({ detail: "Origine refusée" }, { status: 403 });
    }
  }
  const backend = process.env.BACKEND_URL;
  const key = process.env.API_KEY;
  if (!backend || !key) {
    return NextResponse.json({ detail: "BACKEND_URL ou API_KEY non configuré" }, { status: 500 });
  }
  let body: string | undefined;
  if (method === "POST") {
    body = await request.text();
    if (body.length > MAX_BODY) {
      return NextResponse.json({ detail: "Requête trop volumineuse" }, { status: 413 });
    }
  }
  const url = `${backend.replace(/\/$/, "")}/v1/${path}${method === "GET" ? request.nextUrl.search : ""}`;
  try {
    const response = await fetch(url, {
      method, body, cache: "no-store", signal: AbortSignal.timeout(25_000),
      headers: { "X-API-Key": key, "Content-Type": "application/json" },
    });
    return new NextResponse(await response.text(), {
      status: response.status,
      headers: { "Content-Type": response.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json(
      { detail: "Backend injoignable : le PC, l'API ou le tunnel est-il arrêté ?" }, { status: 502 });
  }
}

type Context = { params: Promise<{ path: string[] }> };

export async function GET(request: NextRequest, context: Context) {
  return forward(request, "GET", (await context.params).path);
}

export async function POST(request: NextRequest, context: Context) {
  return forward(request, "POST", (await context.params).path);
}
