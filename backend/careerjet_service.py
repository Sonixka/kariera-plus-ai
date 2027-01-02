import os
from contextvars import ContextVar

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("CAREERJET_API_KEY")
API_URL = "https://search.api.careerjet.net/v4/query"
SITE_URL = "https://kariera-plus-ai.onrender.com/"

# IP adresa a prohlížeč uživatele, který právě hledá (Careerjet je vyžaduje)
visitor = ContextVar("visitor", default=("127.0.0.1", "Mozilla/5.0"))


def search_careerjet(position: str, location: str = ""):
    if not API_KEY:
        raise RuntimeError("CAREERJET_API_KEY není nastavený")

    user_ip, user_agent = visitor.get()
    response = requests.get(
        API_URL,
        params={
            "locale_code": "cs_CZ",
            "keywords": position,
            "location": location,
            "page_size": 50,
            "fragment_size": 300,
            "user_ip": user_ip,
            "user_agent": user_agent,
        },
        auth=(API_KEY, ""),
        headers={"Referer": SITE_URL},
        timeout=15,
    )
    if not response.ok:
        raise RuntimeError(f"{response.status_code}: {response.text[:200]}")

    data = response.json()
    if data.get("type") != "JOBS":
        print(f"Careerjet: {data.get('message')}")
        return []

    return [
        {
            "title": job.get("title", ""),
            "company": job.get("company", ""),
            "location": job.get("locations", ""),
            "salary": job.get("salary", ""),
            "url": job.get("url", ""),
            "source": "Careerjet",
            "source_id": job.get("url", ""),
            "description": job.get("description", ""),
        }
        for job in data.get("jobs", [])
    ]