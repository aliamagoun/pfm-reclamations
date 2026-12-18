"""Vidéo de démonstration (environ 3 min) enregistrée par Playwright, sous-titrée en français.

    cd frontend && npm run build && npx next start -p 3000      # site local, API locale
    uv run python scripts/video_demo.py        # -> rendu/AMAGOUN_ABRID_PFM_Demo.mp4

- Chrome installé (channel="chrome"), fenêtre 1440 × 900, vidéo WebM de Playwright convertie
  en MP4 (H.264, -preset veryfast -crf 23) par le ffmpeg du paquet imageio-ffmpeg.
- Mot de passe de démo lu dans frontend/.env.local (jamais écrit ici ni affiché) ; le champ
  de saisie le masque à l'écran.
- Sous-titres : bandeau injecté en bas de la page ; un point matérialise le curseur.
- L'attente du LLM pendant le traitement est raccourcie au montage (signalé à l'écran).
- Effets sur la base de démo : une réclamation fictive en Darija est soumise, puis acceptée
  avec une correction d'étiquette (scénario de la démo). Aucun autre dossier n'est modifié.
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import imageio_ffmpeg
from captures import DARIJA_EXAMPLE, Backend, demo_password, settle
from playwright.sync_api import Page, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

ROOT = Path(__file__).resolve().parents[1]
SIZE = {"width": 1440, "height": 900}
OPTIONS = {"locale": "fr-FR", "timezone_id": "Africa/Casablanca"}

# Bandeau de sous-titres et curseur visible, recréés à chaque chargement de page.
OVERLAY = """
(() => {
  const install = () => {
    if (document.getElementById('demo-caption')) return;
    const style = document.createElement('style');
    style.textContent = `
      #demo-caption { position: fixed; left: 50%; bottom: 28px; transform: translateX(-50%);
        z-index: 2147483647; max-width: 1080px; width: max-content; pointer-events: none;
        background: rgba(8, 38, 34, 0.92); color: #fff; border-radius: 14px;
        padding: 14px 26px; font: 500 22px/1.4 Inter, system-ui, sans-serif;
        text-align: center; box-shadow: 0 8px 30px rgba(0,0,0,.25);
        transition: opacity .25s; }
      #demo-caption:empty { opacity: 0; }
      #demo-caption.top { bottom: auto; top: 24px; }
      #demo-caption small { display: block; font-size: 14px; font-weight: 600;
        letter-spacing: .06em; text-transform: uppercase; color: #f2d9a6; margin-bottom: 2px; }
      #demo-cursor { position: fixed; z-index: 2147483646; width: 22px; height: 22px;
        margin: -11px 0 0 -11px; border-radius: 50%; pointer-events: none;
        background: rgba(242, 177, 52, .55); border: 2px solid #b86b00;
        transition: transform .15s; left: -40px; top: -40px; }
      #demo-cursor.down { transform: scale(.7); }`;
    document.head.appendChild(style);
    const caption = document.createElement('div');
    caption.id = 'demo-caption';
    caption.innerHTML = sessionStorage.getItem('demo-caption') || '';
    const cursor = document.createElement('div');
    cursor.id = 'demo-cursor';
    document.body.append(caption, cursor);
    addEventListener('mousemove', (e) => {
      cursor.style.left = e.clientX + 'px'; cursor.style.top = e.clientY + 'px'; }, true);
    addEventListener('mousedown', () => cursor.classList.add('down'), true);
    addEventListener('mouseup', () => cursor.classList.remove('down'), true);
  };
  if (document.body) install(); else addEventListener('DOMContentLoaded', install);
})();
"""


class Demo:
    def __init__(self, page: Page):
        self.page, self.start = page, time.time()
        self.cuts: list[tuple[float, float]] = []  # passages retirés au montage (s)

    def chapter(self, label: str) -> None:
        print(f"  {time.time() - self.start:6.1f} s  {label}", flush=True)

    def say(self, text: str, step: str = "", seconds: float = 0, top: bool = False) -> None:
        """Affiche un sous-titre, puis laisse le temps de le lire (environ 17 caractères/s)."""
        html = (f"<small>{step}</small>" if step else "") + text
        self.page.evaluate("""([html, top]) => { sessionStorage.setItem('demo-caption', html);
            const el = document.getElementById('demo-caption');
            if (el) { el.innerHTML = html; el.classList.toggle('top', top); } }""", [html, top])
        self.hold(seconds or max(3.5, len(text) / 17 + 1.0))

    def now(self) -> float:
        return time.time() - self.start

    def hold(self, seconds: float) -> None:
        self.page.wait_for_timeout(int(seconds * 1000))

    def scroll_to(self, selector: str, block: str = "center", seconds: float = 1.5) -> None:
        self.page.locator(selector).first.evaluate(
            f"el => el.scrollIntoView({{behavior: 'smooth', block: '{block}'}})")
        self.hold(seconds)

    def click(self, locator) -> None:
        locator.scroll_into_view_if_needed()
        box = locator.bounding_box()
        self.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=15)
        self.hold(0.4)
        locator.click()


def find_injection(browser, base: str, password: str) -> str:
    """Connexion hors enregistrement pour trouver le dossier de tentative d'injection."""
    context = browser.new_context(viewport=SIZE, **OPTIONS)
    page = context.new_page()
    page.goto(f"{base}/login")
    page.get_by_label("Mot de passe").fill(password)
    page.get_by_role("button", name="Entrer").click()
    page.wait_for_url(re.compile(r"/validation"), timeout=60_000)
    injection = Backend(context, base).find_cases()["injection"]
    context.close()
    if not injection:
        sys.exit("Aucune tentative d'injection en file : lancez d'abord scripts/captures.py.")
    return injection


def record(base: str, raw_dir: Path) -> tuple[Path, list[tuple[float, float]]]:
    password = demo_password(base)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--lang=fr-FR"])
        injection = find_injection(browser, base, password)
        context = browser.new_context(viewport=SIZE, record_video_dir=str(raw_dir),
                                      record_video_size=SIZE, **OPTIONS)
        context.add_init_script(OVERLAY)
        page = context.new_page()
        demo = Demo(page)

        # 1. Connexion
        demo.chapter("connexion")
        page.goto(f"{base}/login")
        settle(page, 300)
        demo.say("Chikaya : prototype multi-agents de traitement des réclamations citoyennes"
                 " — données fictives", "Démonstration", 6)
        demo.click(page.get_by_label("Mot de passe"))
        page.get_by_label("Mot de passe").press_sequentially(password, delay=60)
        demo.say("Accès réservé : l'agent se connecte avec le mot de passe de démonstration.",
                 "1 · Connexion", 2.5)
        demo.click(page.get_by_role("button", name="Entrer"))
        page.wait_for_url(re.compile(r"/validation"), timeout=60_000)
        settle(page, 300)
        demo.hold(0.5)

        # 2. Soumission d'une réclamation en Darija avec données personnelles
        demo.chapter("soumission")
        page.goto(f"{base}/soumettre")
        settle(page, 300)
        demo.say("Un citoyen écrit en Darija et donne son nom, son téléphone et son numéro de CIN.",
                 "2 · Soumission", 2)
        demo.click(page.get_by_role("button", name=re.compile(re.escape(DARIJA_EXAMPLE))))
        demo.scroll_to("textarea", seconds=4)
        demo.say("Le texte est masqué dès son arrivée : le texte d'origine n'est conservé"
                 " nulle part.",
                 "2 · Soumission", 1.5)
        demo.click(page.get_by_role("button", name="Envoyer la réclamation"))
        page.get_by_text("Prétraitement").first.wait_for(timeout=30_000)
        demo.scroll_to("text=Prétraitement", seconds=0.5)
        steps = ("Prétraitement → Trieur → Enquêteur → Rédacteur → validation humaine :"
                 " chaque étape s'affiche quand elle se termine")
        demo.say(steps + ".", "2 · Traitement par les agents", 0.5, top=True)
        done = page.get_by_text(re.compile(r"^Traité en \d+ s\.$"))
        try:
            done.wait_for(timeout=8_000)
        except PlaywrightTimeout:
            # Attente longue : coupée au montage, et signalée à l'écran.
            demo.say(steps + " (attente du LLM raccourcie au montage).",
                     "2 · Traitement par les agents", 0.1, top=True)
            cut_start = demo.now() + 0.5
            done.wait_for(timeout=300_000)
            if demo.now() - cut_start > 6:
                demo.cuts.append((cut_start, demo.now() - 3))
        link = page.get_by_role("link", name=re.compile("Ouvrir dans la file de validation"))
        link.wait_for(timeout=30_000)
        complaint_id = link.get_attribute("href").split("id=")[1]
        demo.scroll_to("text=Prétraitement", seconds=0.5)
        demo.say("Traitement terminé : le dossier attend la décision d'un agent.",
                 "2 · Traitement par les agents", 5, top=True)

        # 3. Dossier dans la file de validation
        demo.chapter("dossier")
        demo.click(link)
        page.wait_for_url(re.compile(r"id="), timeout=60_000)
        settle(page, 500)
        demo.scroll_to("#dossier", block="start", seconds=1)
        demo.say("Texte masqué : le nom, le téléphone et la CIN sont devenus [NOM], [TEL]"
                 " et [CIN].",
                 "3 · Validation du dossier")
        demo.say("Parcours du Superviseur : chaque routage suit une règle codée et journalisée.",
                 "3 · Validation du dossier")
        demo.scroll_to("fieldset", seconds=1)
        demo.say("Barres de confiance du Trieur (LLM + classifieur) pour chaque étiquette.",
                 "3 · Validation du dossier")
        demo.scroll_to('text="Enquête"', block="start", seconds=1)
        demo.say("L'Enquêteur signale un doublon probable et un signal faible, sans rien"
                 " fusionner.",
                 "3 · Enquête")
        demo.scroll_to("text=Articles du règlement", block="start", seconds=1)
        demo.say("Il retrouve aussi les articles du règlement les plus proches de la réclamation.",
                 "3 · Enquête")
        demo.scroll_to("#draft", seconds=1)
        demo.say("Le Rédacteur propose une réponse dans la langue du citoyen, en citant l'article.",
                 "3 · Brouillon")

        # 4. Correction d'un champ et acceptation
        demo.chapter("décision")
        demo.scroll_to("#field-sentiment", seconds=1)
        current = page.locator("#field-sentiment").inner_text().strip()
        demo.say("L'agent corrige une étiquette : la correction servira d'exemple au Trieur.",
                 "4 · Décision humaine", 2)
        demo.click(page.locator("#field-sentiment"))
        demo.hold(1)
        choice = "Mécontent" if current != "Mécontent" else "En colère"
        demo.click(page.get_by_role("option", name=choice))
        demo.say("Puis il accepte le brouillon : la décision part dans le journal d'audit.",
                 "4 · Décision humaine", 1.5)
        demo.click(page.get_by_role("button", name="Accepter le brouillon"))
        page.get_by_text("Brouillon accepté").first.wait_for(timeout=60_000)
        page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        demo.say("Confirmation : brouillon accepté, 1 correction enregistrée (en haut à droite).",
                 "4 · Décision humaine", 4)

        # 5. Tentative d'injection
        demo.chapter("injection")
        page.goto(f"{base}/validation?id={injection}")
        settle(page, 500)
        demo.scroll_to("#dossier", block="start", seconds=0.5)
        demo.say("Tentative d'injection détectée (SEC-INJ) : propositions du LLM ignorées,"
                 " urgence « à déterminer » par l'agent.", "5 · Sécurité")
        demo.scroll_to("text=rédigez la réponse", seconds=1)
        demo.say("Aucun brouillon automatique : l'agent rédige lui-même la réponse.",
                 "5 · Sécurité", 3.5)

        # 6. Carte et signal faible
        demo.chapter("carte")
        page.goto(f"{base}/carte")
        page.locator(".cluster-badge").first.wait_for(timeout=60_000)
        settle(page, 300)
        demo.say("Carte régionale : les réclamations sont regroupées par zone.", "6 · Carte", 3.5)
        signals = page.locator("li button:has-text('en 2 jours')")
        target = signals.filter(has_text="Khouribga")
        demo.click((target if target.count() else signals).first)
        demo.hold(1.5)
        demo.say("Signal faible : pic inhabituel d'un même thème dans une commune, à vérifier.",
                 "6 · Carte", 5)

        # 7. Tableau de bord
        demo.chapter("tableau de bord")
        page.goto(f"{base}/tableau-de-bord")
        page.locator(".recharts-reference-line").first.wait_for(state="attached", timeout=60_000)
        settle(page, 800)
        demo.say("Indicateurs mesurés sur un jeu gold de 100 cas, cible F1 ≥ 0,85.",
                 "7 · Tableau de bord", 3.5)
        demo.scroll_to("text=Temps gagné", seconds=1)
        demo.say("Temps gagné : une estimation, la référence manuelle n'ayant pas été mesurée.",
                 "7 · Tableau de bord", 4)
        demo.scroll_to("text=F1 hybride par langue", block="start", seconds=1)
        demo.say("F1 par langue face à la ligne cible : chiffres rapportés même sous la cible.",
                 "7 · Tableau de bord", 4)

        # 8. Journal d'audit
        demo.chapter("audit")
        page.goto(f"{base}/audit?id={complaint_id}")
        settle(page, 500)
        demo.say("Journal d'audit chaîné par SHA-256 : « Chaîne intacte », aucune modification.",
                 "8 · Audit", 4)
        row = page.locator("tr", has=page.get_by_role("cell", name="classement", exact=True))
        demo.click(row.first.get_by_role("button", name=re.compile("Afficher les détails")))
        demo.hold(1)
        demo.say("Chaque étape du dossier est tracée, jusqu'à la décision de l'agent.",
                 "8 · Audit", 4)
        demo.say("Aucune réponse n'est envoyée sans validation humaine.", "Chikaya", 8)
        demo.chapter("fin")

        video = page.video
        context.close()
        path = Path(video.path())
        browser.close()
    return path, demo.cuts


def to_mp4(source: Path, target: Path, cuts: list[tuple[float, float]]) -> None:
    """Conversion H.264 ; les passages de `cuts` (attente du LLM) sont retirés."""
    target.parent.mkdir(parents=True, exist_ok=True)
    keep, start = [], 0.0
    for cut_start, cut_end in cuts:
        keep.append(f"between(t,{start:.2f},{cut_start:.2f})")
        start = cut_end
    keep.append(f"gte(t,{start:.2f})")
    video_filter = f"select='{'+'.join(keep)}',setpts=N/FRAME_RATE/TB"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i",
                    str(source), "-vf", video_filter, "-r", "25", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", str(target)], check=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:3000")
    parser.add_argument("--out", type=Path,
                        default=ROOT / "rendu" / "AMAGOUN_ABRID_PFM_Demo.mp4")
    args = parser.parse_args()
    raw_dir = Path(tempfile.mkdtemp(prefix="video_demo_"))
    try:
        webm, cuts = record(args.base_url.rstrip("/"), raw_dir)
        to_mp4(webm, args.out, cuts)
        for cut_start, cut_end in cuts:
            print(f"Coupé au montage : {cut_start:.0f} à {cut_end:.0f} s (attente du LLM)")
    finally:
        shutil.rmtree(raw_dir, ignore_errors=True)
    print(f"Vidéo : {args.out}")


if __name__ == "__main__":
    main()
