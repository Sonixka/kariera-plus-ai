import re

# Dovednosti, které v nabídkách rozpoznáme: název -> jeho různé zápisy
SKILLS = {
    "python": [], "java": [], "javascript": ["js"], "typescript": [],
    "html": ["html5"], "css": ["css3"], "sql": ["mysql", "postgresql", "postgres", "sqlite"],
    "git": ["github", "gitlab"], "docker": [], "kubernetes": [], "linux": [],
    "fastapi": [], "django": [], "flask": [], "react": [], "angular": [], "vue": [],
    "node.js": ["nodejs"], "php": [], "c#": [], "c++": [], ".net": ["asp.net"],
    "rest api": [], "ci/cd": [], "testování": ["testing", "pytest", "testování softwaru"],
    "excel": ["excelu"], "angličtina": ["angličtiny", "english"],
}


def contains(text: str, skill: str) -> bool:
    """Hledá celé slovo, aby se "java" nenašla v "javascript"."""
    return any(
        re.search(rf"(?<!\w){re.escape(term)}(?![\w+#])", text)
        for term in [skill, *SKILLS.get(skill, [])]
    )


def canonical(skill: str) -> str:
    return next((name for name, aliases in SKILLS.items() if skill in aliases), skill)


def calculate_job_match(job: dict, skills: str = ""):
    """Kolik z dovedností požadovaných nabídkou uživatel umí."""
    user_skills = list(dict.fromkeys(
        canonical(s.strip().lower()) for s in skills.split(",") if s.strip()
    ))
    text = f"{job.get('title') or ''} {job.get('description') or ''}".lower()

    # Požadavky nabídky (i tvoje dovednosti mimo seznam, pokud je zmiňuje)
    required = [s for s in dict.fromkeys([*SKILLS, *user_skills]) if contains(text, s)]

    matched = [s for s in required if s in user_skills]
    missing = [s for s in required if s not in user_skills] if user_skills else []
    score = round(len(matched) / len(required) * 100) if user_skills and required else None

    if score is None:
        level = "Shodu nelze vyhodnotit"
        recommendation = "Shodu nelze vyhodnotit."
    elif score >= 80:
        level, recommendation = "Vysoká shoda", "Doporučuji reagovat."
    elif score >= 50:
        level, recommendation = "Střední shoda", "Nabídku stojí za to zvážit."
    else:
        level, recommendation = "Nízká shoda", "Nabídka chce hlavně jiné dovednosti."

    explanation = (
        f"Umíš {len(matched)} z {len(required)} rozpoznaných požadavků."
        if score is not None
        else "Chybí údaje pro porovnání."
    )

    return {
        "match_score": score,
        "match_level": level,
        "matched_skills": matched,
        "missing_skills": missing,
        "recommendation": recommendation,
        "match_explanation": explanation,
    }