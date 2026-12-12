# -*- coding: utf-8 -*-
"""
Revizo Agent — serveur local qui garde ta clé API Mistral CÔTÉ SERVEUR.
L'application Revizo (GitHub Pages) appelle ce serveur ; la clé ne circule
jamais dans le navigateur ni dans localStorage.

Lancement :
    export MISTRAL_API_KEY="ta-clé"        # reste sur cette machine
    uv run python main.py                  # écoute sur http://0.0.0.0:8010

Endpoints :
    GET  /health                → état du serveur (clé présente ?)
    POST /v1/chat/completions   → relais compatible OpenAI (l'app Revizo l'utilise)
                                  • les modèles "réflexion" (magistral, o4-mini)
                                    sont mappés sur magistral-medium-latest
                                  • tout autre modèle → mistral-small-latest
                                  • la température est retirée pour les modèles
                                    de raisonnement (ils la refusent)
    POST /agent/summary         → pipeline « professeur » autonome :
                                  1. 📖 Lecture : cartographie exhaustive avec
                                     citations verbatim (modèle de raisonnement)
                                  2. ✍️ Rédaction : fiche essentiel ≈20% (rapide)
                                  3. 🔍 Vérification : rejet de ce qui est
                                     inventé, déformé ou hors chapitre
"""
import os
import re
import json
import unicodedata

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware import Middleware
from starlette.routing import Route

MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
REASON = "magistral-medium-latest"   # lecture + vérification
FAST = "mistral-small-latest"        # rédaction


class APIErr(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def friendly(status: int) -> str:
    return {
        401: "clé refusée par Mistral (401) — vérifie MISTRAL_API_KEY côté serveur",
        402: "crédits épuisés (402) — approvisionne le compte sur console.mistral.ai (Facturation)",
        403: "modèle indisponible pour ce compte (403)",
        429: "quota dépassé (429) — réessaie plus tard",
    }.get(status, f"erreur Mistral {status}")


def key() -> str:
    return os.environ.get("MISTRAL_API_KEY", "").strip()


def norm_model(model: str) -> str:
    m = str(model or "").lower()
    return REASON if ("magistral" in m or m == "o4-mini") else FAST


# ── Appel Mistral ──────────────────────────────────────────────────────────
async def mistral_chat(model: str, prompt: str, json_mode: bool = False) -> str:
    k = key()
    if not k:
        raise APIErr(500, "MISTRAL_API_KEY absente côté serveur — exporte-la puis relance")
    body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if model != REASON:                       # les modèles de raisonnement refusent temperature
        body["temperature"] = 0.1 if json_mode else 0.5
    try:
        async with httpx.AsyncClient(timeout=180) as c:
            r = await c.post(MISTRAL_URL, headers={"Authorization": "Bearer " + k}, json=body)
    except httpx.HTTPError as e:
        raise APIErr(502, "serveur agent : réseau bloqué vers api.mistral.ai (" + type(e).__name__ + ")")
    if r.status_code != 200:
        raise APIErr(r.status_code, friendly(r.status_code))
    return r.json()["choices"][0]["message"]["content"]


def parse_json(txt: str) -> dict:
    try:
        return json.loads(txt[str(txt).find("{"): str(txt).rfind("}") + 1])
    except Exception:
        return {}


# ── Vérification locale anti-hallucination (miroir de l'app) ───────────────
def norm(s) -> str:
    s = unicodedata.normalize("NFD", str(s or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s).strip()


def src_ok(src: str, text: str) -> bool:
    """Vrai si src est une citation verbatim OU si ≥70 % de ses mots figurent dans le texte."""
    s, t = norm(src), norm(text)
    if not s:
        return True
    if s in t:
        return True
    ws = s.split()
    if len(ws) < 3:
        return False
    tw = set(t.split())
    return len(set(ws) & tw) / len(set(ws)) >= 0.7


# ── Prompts du pipeline « professeur » ─────────────────────────────────────
def CART(title: str, t: str) -> str:
    return (
        "Tu es un lecteur expert et rigoureux. Lis INTÉGRALEMENT ce chapitre de cours et extrais "
        "une cartographie exhaustive des connaissances. Pour CHAQUE élément, fournis « src » : la "
        "citation VERBATIM (extrait exact, mot pour mot) du texte qui le prouve. N'invente rien.\n"
        'Réponds STRICTEMENT en JSON : {"notes":[{"type":"def|cle|liste|chiffre|exemple|piege",'
        '"t":"terme","x":"contenu","src":"citation exacte"}]}\n\n'
        "Chapitre : " + title + "\nTexte :\n" + t
    )


def AIP(title: str, t: str, notes: str) -> str:
    return (
        "Tu es un professeur qui prépare une fiche de révision façon bristol : essentiel seulement "
        "(≈20 % du cours), mots-clés plutôt que phrases longues, définitions en 1-2 phrases, une "
        "définition explique un CONCEPT (jamais un nom propre seul), reformulation fidèle, aucune "
        "invention : tout doit provenir du texte et des notes.\n"
        'Réponds STRICTEMENT en JSON : {"plan":["titre de partie"],"essentiel":["point clé"],'
        '"definitions":[{"t":"terme","x":"définition 1-2 phrases"}],"points":["..."],'
        '"cartes":[{"q":"question","a":"réponse","type":"def|key|arg|hyp|cmp|trap"}]}\n\n'
        "Chapitre : " + title + "\nTexte :\n" + t
        + ("\n\nNOTES DE LECTURE (extraites du même texte — reprends chacune d'elles) :\n" + notes if notes else "")
    )


def VER(title: str, t: str, items: str) -> str:
    return (
        "Tu es un vérificateur ADVERSARIAL, sceptique et exigeant. Compare chaque élément au texte. "
        "Rejette (discard) tout élément inventé, déformé, exagéré, hors chapitre ou dont la source "
        "n'apparaît pas dans le texte. Garde le reste.\n"
        'Réponds STRICTEMENT en JSON : {"discard":[{"id":"...","why":"..."}]}\n\n'
        "Chapitre : " + title + "\nTexte :\n" + t + "\n\nÉléments à vérifier :\n" + items
    )


# ── Endpoints ───────────────────────────────────────────────────────────────
async def health(request: Request):
    return JSONResponse({
        "ok": True,
        "key": bool(key()),
        "models": REASON + " (réflexion) · " + FAST + " (rapide)",
        "service": "revizo-agent",
    })


async def chat_relay(request: Request):
    """Relais compatible OpenAI : reçoit le corps standard, mappe le modèle, transmet."""
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": {"message": "corps JSON invalide"}}, status_code=400)
    mapped = norm_model(data.get("model"))
    if mapped == REASON:
        data.pop("temperature", None)          # les modèles de raisonnement la rejettent
    data["model"] = mapped
    k = key()
    if not k:
        return JSONResponse({"error": {"message": "MISTRAL_API_KEY absente côté serveur"}}, status_code=500)
    try:
        async with httpx.AsyncClient(timeout=180) as c:
            r = await c.post(MISTRAL_URL, headers={"Authorization": "Bearer " + k}, json=data)
    except httpx.HTTPError as e:
        return JSONResponse({"error": {"message": "serveur agent : réseau bloqué vers api.mistral.ai (" + type(e).__name__ + ")"}}, status_code=502)
    if r.status_code != 200:
        return JSONResponse({"error": {"message": friendly(r.status_code)}}, status_code=r.status_code)
    return JSONResponse(r.json())


async def agent_summary(request: Request):
    """Pipeline complet : Lecture → Rédaction → Vérification. Retourne une fiche structurée."""
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": {"message": "corps JSON invalide"}}, status_code=400)
    title = str(data.get("title") or "Cours")
    text = str(data.get("text") or "").strip()
    if len(text) < 40:
        return JSONResponse({"error": {"message": "texte trop court"}}, status_code=400)
    text14 = text[:14000]
    stats = {"lecture": 0, "gardes": 0, "rejetes": 0}

    # 1. LECTURE — cartographie sourcée par le modèle de raisonnement
    try:
        notes_raw = parse_json(await mistral_chat(REASON, CART(title, text14), json_mode=True))
    except APIErr as e:
        return JSONResponse({"error": {"message": "📖 " + e.message}}, status_code=e.status)
    notes = [n for n in notes_raw.get("notes", []) if isinstance(n, dict) and n.get("x") and src_ok(n.get("src"), text14)]
    stats["lecture"] = len(notes)
    notes_txt = "\n".join(
        "- [" + str(n.get("type") or "cle") + "] " + (str(n.get("t")) + " : " if n.get("t") else "") + str(n.get("x"))[:160]
        for n in notes[:40]
    )

    # 2. RÉDACTION — fiche façon bristol par le modèle rapide
    try:
        draft = parse_json(await mistral_chat(FAST, AIP(title, text14, notes_txt), json_mode=True))
    except APIErr as e:
        return JSONResponse({"error": {"message": "✍️ " + e.message}}, status_code=e.status)

    # 3. VÉRIFICATION — le modèle de raisonnement rejette l'inventé
    ess = [str(x).strip() for x in draft.get("essentiel", []) if str(x or "").strip()]
    defs = [{"t": str(d.get("t") or "").strip(), "x": str(d.get("x") or "").strip()} for d in draft.get("definitions", []) if isinstance(d, dict) and d.get("t") and d.get("x")]
    pts = [str(x).strip() for x in draft.get("points", []) if str(x or "").strip()]
    cards = [{"q": str(c.get("q") or "").strip(), "a": str(c.get("a") or "").strip(), "type": str(c.get("type") or "def")} for c in draft.get("cartes", []) if isinstance(c, dict) and c.get("q") and c.get("a")]
    items = [{"id": "e" + str(i), "x": x} for i, x in enumerate(ess)]
    items += [{"id": "d" + str(i), "x": d["t"] + " : " + d["x"]} for i, d in enumerate(defs)]
    items += [{"id": "p" + str(i), "x": x} for i, x in enumerate(pts)]
    items += [{"id": "c" + str(i), "x": c["q"] + " → " + c["a"]} for i, c in enumerate(cards)]
    body = "\n".join(str(i + 1) + ". [" + it["id"] + "] " + it["x"][:200] for i, it in enumerate(items))[:8000]
    if body:
        try:
            ver = parse_json(await mistral_chat(REASON, VER(title, text14, body), json_mode=True))
            bad = {str(d.get("id")) for d in ver.get("discard", []) if isinstance(d, dict)}
            if bad:
                ess = [x for i, x in enumerate(ess) if "e" + str(i) not in bad]
                defs = [d for i, d in enumerate(defs) if "d" + str(i) not in bad]
                pts = [x for i, x in enumerate(pts) if "p" + str(i) not in bad]
                cards = [c for i, c in enumerate(cards) if "c" + str(i) not in bad]
                stats["rejetes"] = len(bad)
        except APIErr:
            pass  # la vérification échoue → on garde le double filtre local
    stats["gardes"] = len(ess) + len(defs) + len(pts) + len(cards)

    plan = [str(x).strip() for x in draft.get("plan", []) if str(x or "").strip()]
    return JSONResponse({
        "title": title,
        "plan": plan,
        "essentiel": ess,
        "definitions": defs,
        "points": pts,
        "cartes": cards,
        "stats": stats,
    })


app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/v1/chat/completions", chat_relay, methods=["POST", "OPTIONS"]),
        Route("/agent/summary", agent_summary, methods=["POST", "OPTIONS"]),
    ],
    middleware=[Middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])],
)

if __name__ == "__main__":
    print("Revizo Agent — http://0.0.0.0:" + os.environ.get("PORT", "8010") + "  (clé présente : " + str(bool(key())) + ")")
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8010")))
