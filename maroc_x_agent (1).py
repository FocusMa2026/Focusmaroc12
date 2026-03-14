#!/usr/bin/env python3
"""
🇲🇦 ATLAS GEOPOLITICS — Agent de veille automatique X (Twitter)
Cherche les news Maroc → Génère tweet AR/FR → Poste toutes les heures
"""

import os
import time
import json
import random
import logging
import schedule
from datetime import datetime
import anthropic
import tweepy
import requests
from bs4 import BeautifulSoup

# ─────────────────────────────────────────────
#  CONFIGURATION — remplis ces variables
# ─────────────────────────────────────────────

# Clés API X (Twitter) — obtenues sur developer.x.com
X_API_KEY            = os.getenv("X_API_KEY",            "nZ0ZSk8dFacl9NysG1FJROERv")
X_API_SECRET         = os.getenv("X_API_SECRET",         "qYEQdYZDkfWBHNzLTXzeoLiyppjT24S46LfrNde3Pi40N6SUlV")
X_ACCESS_TOKEN       = os.getenv("X_ACCESS_TOKEN",        "2017198681812844544-H1j1MPfvyWHlCxDe210qya7j63WyIW")
X_ACCESS_TOKEN_SECRET= os.getenv("X_ACCESS_TOKEN_SECRET", "mPIe9gpavLAA5K9E1t4bEG5GVoPwnr6PFRgMbNsE7PPqp")
X_BEARER_TOKEN       = os.getenv("X_BEARER_TOKEN",        "AAAAAAAAAAAAAAAAAAAAAGkX8QEAAAAARJKwgWU4SmO5MnVDRsquVtCh%2B1M%3DdNFkm5PqPglYYXs1RcDBYPFs8bILQ3FbG1PD8yPzUjFY2fnzR4")

# Clé API Anthropic (Claude)
ANTHROPIC_API_KEY    = os.getenv("ANTHROPIC_API_KEY",     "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")

# Intervalle en heures
POSTING_INTERVAL_HOURS = 1

# Mode test : True = affiche le tweet sans poster, False = poste vraiment
DRY_RUN = False

# ─────────────────────────────────────────────
#  LOGGING
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("atlas_bot.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("AtlasBot")

# ─────────────────────────────────────────────
#  SOURCES DE NEWS MAROC
# ─────────────────────────────────────────────

NEWS_SOURCES = [
    {"name": "Le360",        "url": "https://fr.le360.ma/politique/",    "lang": "fr"},
    {"name": "Hespress FR",  "url": "https://fr.hespress.com/",           "lang": "fr"},
    {"name": "TelQuel",      "url": "https://telquel.ma/category/maroc/", "lang": "fr"},
    {"name": "Medias24",     "url": "https://www.medias24.com/",          "lang": "fr"},
    {"name": "MAP",          "url": "https://www.mapnews.ma/fr",          "lang": "fr"},
]

THEMES = [
    "politique intérieure marocaine",
    "économie et finances du Maroc",
    "diplomatie et géopolitique marocaine",
    "Sahara marocain",
    "investissements et projets au Maroc",
    "énergie et développement durable Maroc",
    "relations Maroc-UE",
    "relations Maroc-Afrique",
]

# ─────────────────────────────────────────────
#  MODULES
# ─────────────────────────────────────────────

def scrape_news_headlines() -> list[dict]:
    """Scrape les titres des sites d'actualité marocains."""
    headlines = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AtlasBot/1.0)"}

    for source in NEWS_SOURCES:
        try:
            r = requests.get(source["url"], headers=headers, timeout=10)
            soup = BeautifulSoup(r.text, "html.parser")

            # Extraction générique : balises h2, h3, a avec texte > 30 chars
            tags = soup.find_all(["h2", "h3"], limit=5)
            for tag in tags:
                text = tag.get_text(strip=True)
                if len(text) > 30 and "Maroc" not in text or True:
                    headlines.append({
                        "title": text,
                        "source": source["name"],
                        "url": source["url"]
                    })
        except Exception as e:
            log.warning(f"Impossible de scraper {source['name']}: {e}")

    log.info(f"✅ {len(headlines)} titres collectés depuis {len(NEWS_SOURCES)} sources")
    return headlines[:8]  # On garde les 8 plus récents


def generate_tweet_with_claude(headlines: list[dict]) -> str:
    """Appelle Claude pour générer un tweet bilingue AR/FR percutant."""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    theme = random.choice(THEMES)
    headlines_text = "\n".join(
        [f"- [{h['source']}] {h['title']}" for h in headlines]
    ) if headlines else "Pas de titres disponibles, utilise tes connaissances récentes."

    prompt = f"""Tu es le gestionnaire du compte X @AtlasGeopolitics, dédié à la politique et l'économie du Maroc.

Voici les derniers titres d'actualité marocaine collectés :
{headlines_text}

Thème du moment : {theme}

Génère UN seul tweet percutant en mélange arabe/français (style journalistique, analytique, pro-Maroc).
Règles strictes :
- Maximum 280 caractères (espaces inclus)
- Commence par un emoji drapeau 🇲🇦 ou un emoji thématique
- Mélange naturel arabe et français (ex: phrase en arabe + explication en FR, ou inverse)
- Inclus 2-3 hashtags pertinents en fin (#MarocPolitique #المغرب etc.)
- Ton : analytique, professionnel, engagé — jamais alarmiste
- Cite une info concrète si possible (chiffre, nom, événement)
- Ne mets PAS de guillemets autour du tweet

Réponds UNIQUEMENT avec le texte du tweet, sans aucune explication."""

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )

    tweet = message.content[0].text.strip()
    tweet = tweet.strip('"\'')

    log.info(f"📝 Tweet généré ({len(tweet)} chars) :\n{tweet}")
    return tweet


def post_to_x(tweet_text: str) -> bool:
    """Poste le tweet sur X via l'API v2."""
    if DRY_RUN:
        log.info(f"[DRY RUN] Tweet NON posté :\n{tweet_text}")
        return True

    try:
        client = tweepy.Client(
            bearer_token=X_BEARER_TOKEN,
            consumer_key=X_API_KEY,
            consumer_secret=X_API_SECRET,
            access_token=X_ACCESS_TOKEN,
            access_token_secret=X_ACCESS_TOKEN_SECRET
        )
        response = client.create_tweet(text=tweet_text)
        tweet_id = response.data["id"]
        log.info(f"✅ Tweet posté ! ID: {tweet_id} → https://x.com/i/web/status/{tweet_id}")
        return True
    except tweepy.TweepyException as e:
        log.error(f"❌ Erreur Twitter : {e}")
        return False


def log_tweet(tweet_text: str, posted: bool):
    """Sauvegarde chaque tweet dans un fichier JSON local."""
    entry = {
        "datetime": datetime.now().isoformat(),
        "tweet": tweet_text,
        "posted": posted,
        "chars": len(tweet_text)
    }
    try:
        with open("tweets_log.json", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as e:
        log.warning(f"Log JSON échoué : {e}")


# ─────────────────────────────────────────────
#  BOUCLE PRINCIPALE
# ─────────────────────────────────────────────

def run_agent():
    """Cycle complet : scrape → génère → poste → log."""
    log.info("=" * 50)
    log.info("🚀 Lancement du cycle AtlasGeopolitics")
    log.info("=" * 50)

    # 1. Collecte des news
    headlines = scrape_news_headlines()

    # 2. Génération du tweet avec Claude
    tweet = generate_tweet_with_claude(headlines)

    # 3. Vérification de la longueur
    if len(tweet) > 280:
        log.warning(f"Tweet trop long ({len(tweet)} chars), troncature...")
        tweet = tweet[:277] + "..."

    # 4. Publication sur X
    posted = post_to_x(tweet)

    # 5. Log local
    log_tweet(tweet, posted)

    log.info(f"✅ Cycle terminé. Prochain post dans {POSTING_INTERVAL_HOURS}h.")


def main():
    log.info("🇲🇦 AtlasGeopolitics Bot — Démarrage")
    log.info(f"Mode : {'DRY RUN (test)' if DRY_RUN else 'PRODUCTION'}")
    log.info(f"Intervalle : toutes les {POSTING_INTERVAL_HOURS} heure(s)")

    # Premier post immédiat au démarrage
    run_agent()

    # Planification horaire
    schedule.every(POSTING_INTERVAL_HOURS).hours.do(run_agent)

    log.info("⏰ Planificateur actif. Ctrl+C pour arrêter.")
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
