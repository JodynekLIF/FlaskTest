"""
Naplnění databáze úvodními daty + vytvoření uživatele.

Spuštění:
    python seed.py

Pokud už v DB nějaká data existují, skript je ponechá. Pro tvrdý reset
smaž `archiver.db` a spusť seed znovu.
"""

from __future__ import annotations

from db import SessionLocal, init_db
from models import Section, Item, User


SECTIONS = [
    (1, "Test 1", "Návrhy a koncepty"),
    (2, "Test 2", "Komponenty"),
    (3, "Test 3", "Revize"),
    (4, "Test 4", "Archiv"),
]

ITEMS = [
    ("Briefing — výchozí dokument",     "Pozadí projektu, cíle a omezení",       1, "open",   "Návrh",      1, ["JN", "TM"],       "22. 5."),
    ("Mapa uživatelských toků",         "Onboarding, hlavní úkoly, edge cases",  1, "open",   "Návrh",      1, ["KŠ"],             "21. 5."),
    ("Knihovna barev a typografie",     "Tokeny, kontrasty, hierarchie",         2, "review", "Komponenta", 2, ["JN"],             "20. 5."),
    ("Komponenty — Tlačítka & vstupy",  "Varianty, stavy, přístupnost",          2, "open",   "Komponenta", 2, ["KŠ", "JN", "TM"], "19. 5."),
    ("Navigace a hlavní layout",        "Pravé menu, levý seznam, responzivita", 2, "review", "Komponenta", 2, ["KŠ"],             "19. 5."),
    ("Revize — Sprint 04",              "Připomínky klienta a vnitřní poznámky", 3, "review", "Revize",     3, ["TM", "KŠ"],       "18. 5."),
    ("Revize — Přístupnost (WCAG AA)",  "Kontrasty, focus stav, čtečka",         3, "open",   "Revize",     3, ["JN"],             "17. 5."),
    ("Brand guidelines v1",             "Logo, mřížka, fotografický jazyk",      4, "done",   "Archiv",     4, ["KŠ"],             "02. 5."),
    ("Výzkum — Konkurence",             "Audit 8 produktů, závěry",              4, "done",   "Archiv",     4, ["JN", "TM"],       "28. 4."),
    ("Workshop — Definice problému",    "Sticky-notes, klastrování, hlasování",  4, "done",   "Archiv",     4, ["KŠ", "TM"],       "22. 4."),
    ("Změnový log",                     "Verze 0.1 – 0.7, otevřené úkoly",       3, "open",   "Revize",     3, ["KŠ"],             "dnes"),
    ("Příprava prezentace klientovi",   "Příběh, deck, mockupy",                 1, "open",   "Návrh",      1, ["JN"],             "dnes"),
]

USERS = [
    # (username, name, email, role, initials, color, password)
    ("jodynek", "Jan Jodýnek", "jodynek@lif.cz", "Admin", "JJ", "#1a1612", "jodynek"),
]


def main() -> None:
    init_db()
    with SessionLocal() as s:

        # ── sekce ──────────────────────────────────────────
        for sid, name, subtitle in SECTIONS:
            if not s.get(Section, sid):
                s.add(Section(id=sid, name=name, subtitle=subtitle))
        s.commit()

        # ── uživatelé ──────────────────────────────────────
        added_users = 0
        for username, name, email, role, initials, color, password in USERS:
            exists = s.query(User).filter(User.username == username).first()
            if exists:
                continue
            u = User(
                username=username, name=name, email=email,
                role=role, initials=initials, color=color,
            )
            u.set_password(password)
            s.add(u)
            added_users += 1
        s.commit()
        if added_users:
            print(f"✓ Vytvořeno {added_users} uživatelů.")
        else:
            print("i Uživatelé už existují — seed přeskočen.")

        # ── položky ────────────────────────────────────────
        if s.query(Item).count() == 0:
            for title, sub, section, status, tag, tagN, who, date in ITEMS:
                s.add(Item(
                    title=title, sub=sub, section=section, status=status,
                    tag=tag, tagN=tagN, who=who, date=date,
                ))
            s.commit()
            print(f"✓ Vloženo {len(ITEMS)} položek a {len(SECTIONS)} sekcí.")
        else:
            n = s.query(Item).count()
            print(f"i DB už obsahuje {n} položek — seed přeskočen.")

    print()
    print("Hotovo. Spusť `python app.py` a přihlas se:")
    for username, _, _, _, _, _, password in USERS:
        print(f"   uživatel: {username} / heslo: {password}")


if __name__ == "__main__":
    main()
