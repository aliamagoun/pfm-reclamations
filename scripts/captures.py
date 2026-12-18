"""Captures d'écran du frontend pour le rapport (rapport/figures/*.png), reproductibles.

    cd frontend && npm run build && npx next start -p 3000      # site local, API locale
    uv run python scripts/captures.py                            # toutes les captures
    uv run python scripts/captures.py --only carte audit         # une partie seulement
    uv run python scripts/captures.py --base-url https://pfm-reclamations.vercel.app

- Chrome installé sur la machine (channel="chrome") : aucun navigateur n'est téléchargé.
- Fenêtre 1440 × 900, deviceScaleFactor 2, PNG ; mobile : 390 × 844.
- Mot de passe de démo lu dans frontend/.env.local (site local) ou frontend/.env.vercel.local
  (autre URL) ; il n'est ni écrit ici ni affiché.
- Chaque capture attend la fin des chargements (aucun squelette, aucun indicateur actif).
- Aucune décision n'est prise sur les dossiers. Si la file ne contient pas de dossier en
  Darija avec données masquées ou de tentative d'injection, l'exemple correspondant de la
  page Soumettre est envoyé (une réclamation fictive de plus dans la base de démo).
  La page Soumettre n'est capturée qu'à l'occasion d'un envoi : sans --soumettre, elle n'est
  refaite que si soumettre.png manque.
"""

import argparse
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import BrowserContext, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "rapport" / "figures"
DESKTOP = {"width": 1440, "height": 900}
MOBILE = {"width": 390, "height": 844}
NAMES = ["connexion", "soumettre", "validation_file", "validation_dossier",
         "validation_injection", "carte", "tableau_de_bord", "audit", "validation_mobile"]
DARIJA_EXAMPLE = "Coupure d'eau avec données personnelles"
INJECTION_EXAMPLE = "Tentative d'injection"


def demo_password(base_url: str) -> str:
    local = re.match(r"https?://(localhost|127\.0\.0\.1)", base_url)
    env = ROOT / "frontend" / (".env.local" if local else ".env.vercel.local")
    for line in env.read_text("utf-8").splitlines():
        if line.startswith("DEMO_PASSWORD="):
            return line.split("=", 1)[1].strip().strip('"')
    sys.exit(f"DEMO_PASSWORD absent de {env.name}")


def settle(page: Page, extra_ms: int = 600) -> None:
    """Attend la fin des chargements : réseau calme, plus de squelette ni d'indicateur."""
    page.wait_for_load_state("networkidle")
    page.wait_for_function(
        """() => !document.querySelector('[data-slot=skeleton], [aria-busy=true], .animate-spin')
                 && [...document.querySelectorAll('img.leaflet-tile')]
                      .every(img => img.classList.contains('leaflet-tile-loaded'))""",
        timeout=120_000)
    page.evaluate("document.fonts.ready")
    page.mouse.move(2, 2)  # aucune info-bulle ni survol parasite
    page.wait_for_timeout(extra_ms)


def shot(page: Page, name: str, full_page: bool = False) -> None:
    """Pleine page : la fenêtre prend la hauteur du contenu (barre latérale fixe complète)."""
    path = OUT / f"{name}.png"
    viewport = page.viewport_size
    if full_page:
        for _ in range(3):  # la hauteur peut changer quand la fenêtre grandit
            height = page.evaluate("document.documentElement.scrollHeight")
            if height == page.viewport_size["height"]:
                break
            page.set_viewport_size({"width": viewport["width"], "height": height})
            page.wait_for_timeout(400)
        settle(page, 800)
    page.screenshot(path=str(path), animations="disabled")
    page.set_viewport_size(viewport)
    print(f"  {path.relative_to(ROOT)}")


class Backend:
    """Appels à l'API par le proxy du site (cookie de session du navigateur, pas de clé)."""

    def __init__(self, context: BrowserContext, base_url: str):
        self.request, self.base = context.request, base_url

    def get(self, path: str) -> dict | list:
        for _ in range(10):
            response = self.request.get(f"{self.base}/api/backend/{path}", timeout=120_000)
            if response.status == 429:  # limite de débit de l'API
                time.sleep(5)
                continue
            if not response.ok:
                raise RuntimeError(f"GET {path} : {response.status}")
            return response.json()
        raise RuntimeError(f"GET {path} : limite de débit")

    def wait_processed(self, complaint_id: str, timeout_s: int = 300) -> dict:
        start = time.time()
        while time.time() - start < timeout_s:
            detail = self.get(f"complaints/{complaint_id}")
            if detail["status"] != "en_traitement":
                return detail
            time.sleep(3)
        raise TimeoutError(f"{complaint_id} toujours en traitement")

    def find_cases(self) -> dict[str, str | None]:
        found = {"darija": None, "injection": None}
        for item in self.get("queue"):
            detail = self.get(f"complaints/{item['id']}")
            text = detail["text_masked"]
            if (not found["darija"] and detail["language"] == "darija_ar" and detail.get("draft")
                    and all(tag in text for tag in ("[NOM]", "[TEL]", "[CIN]"))):
                found["darija"] = detail["id"]
            if not found["injection"] and (detail.get("injection") or {}).get("suspected"):
                found["injection"] = detail["id"]
            time.sleep(0.5)
        return found


def submit_from_ui(page: Page, base: str, example: str) -> str:
    """Envoie un exemple de la page Soumettre et attend la fin du traitement."""
    page.goto(f"{base}/soumettre")
    settle(page)
    page.get_by_role("button", name=re.compile(re.escape(example))).click()
    page.get_by_role("button", name="Envoyer la réclamation").click()
    page.get_by_text(re.compile(r"^Traité en \d+ s\.$")).wait_for(timeout=300_000)
    link = page.get_by_role("link", name=re.compile("Ouvrir dans la file de validation"))
    link.wait_for(timeout=30_000)
    return link.get_attribute("href").split("id=")[1]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:3000")
    parser.add_argument("--only", nargs="*", choices=NAMES)
    parser.add_argument("--soumettre", action="store_true",
                        help="refaire soumettre.png (envoie une réclamation fictive)")
    args = parser.parse_args()
    base, wanted = args.base_url.rstrip("/"), set(args.only or NAMES)
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--lang=fr-FR"])
        options = {"device_scale_factor": 2, "locale": "fr-FR",
                   "timezone_id": "Africa/Casablanca", "reduced_motion": "reduce"}
        context = browser.new_context(viewport=DESKTOP, **options)
        page = context.new_page()

        # 1. Connexion : capture avec le champ vide, puis ouverture de session.
        page.goto(f"{base}/login")
        settle(page)
        if "connexion" in wanted:
            page.get_by_label("Mot de passe").fill("")
            shot(page, "connexion")
        page.get_by_label("Mot de passe").fill(demo_password(base))
        page.get_by_role("button", name="Entrer").click()
        page.wait_for_url(re.compile(r"/validation"), timeout=60_000)
        backend = Backend(context, base)

        # Dossiers nécessaires : trouvés dans la file, sinon soumis.
        cases = backend.find_cases()
        redo_submit = "soumettre" in wanted and (args.soumettre
                                                 or not (OUT / "soumettre.png").exists())
        if redo_submit:
            example = INJECTION_EXAMPLE if cases["darija"] and not cases["injection"] \
                else DARIJA_EXAMPLE
            new_id = submit_from_ui(page, base, example)
            settle(page)
            shot(page, "soumettre", full_page=True)
            cases["injection" if example == INJECTION_EXAMPLE else "darija"] = new_id
        for key, example in (("darija", DARIJA_EXAMPLE), ("injection", INJECTION_EXAMPLE)):
            if not cases[key] and {f"validation_{'dossier' if key == 'darija' else key}"} & wanted:
                cases[key] = submit_from_ui(page, base, example)
        for key in ("darija", "injection"):
            if cases[key]:
                backend.wait_processed(cases[key])

        if "validation_file" in wanted:
            page.goto(f"{base}/validation")
            settle(page, 1000)
            shot(page, "validation_file")
        if "validation_dossier" in wanted:
            page.goto(f"{base}/validation?id={cases['darija']}")
            settle(page, 1000)
            shot(page, "validation_dossier", full_page=True)
        if "validation_injection" in wanted:
            page.goto(f"{base}/validation?id={cases['injection']}")
            settle(page, 1000)
            shot(page, "validation_injection", full_page=True)

        if "carte" in wanted:
            page.goto(f"{base}/carte")
            page.locator(".cluster-badge").first.wait_for(timeout=60_000)
            settle(page)
            signals = page.locator("li button:has-text('en 2 jours')")
            target = signals.filter(has_text="Khouribga")
            (target if target.count() else signals).first.click()
            page.wait_for_timeout(2000)  # recentrage de la carte
            settle(page, 1000)
            shot(page, "carte", full_page=True)

        if "tableau_de_bord" in wanted:
            page.goto(f"{base}/tableau-de-bord")
            page.locator(".recharts-reference-line").first.wait_for(state="attached",
                                                                    timeout=60_000)
            settle(page, 2000)  # fin de l'animation des barres
            shot(page, "tableau_de_bord", full_page=True)

        if "audit" in wanted:
            # Journal filtré sur le dossier en Darija : quelques lignes, capture complète.
            page.goto(f"{base}/audit?id={cases['darija']}")
            settle(page)
            row = page.locator("tr", has=page.get_by_role("cell", name="classement", exact=True))
            row.first.get_by_role("button", name=re.compile("Afficher les détails")).click()
            settle(page)
            shot(page, "audit", full_page=True)

        if "validation_mobile" in wanted:
            mobile = browser.new_context(viewport=MOBILE, is_mobile=True, has_touch=True,
                                         storage_state=context.storage_state(), **options)
            mpage = mobile.new_page()
            mpage.goto(f"{base}/validation")
            settle(mpage, 1000)
            shot(mpage, "validation_mobile")
            mobile.close()

        browser.close()


if __name__ == "__main__":
    main()
