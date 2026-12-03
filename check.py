#!/usr/bin/env python3
"""Impro-Platz-Wächter: prüft, ob beim MVHS-Kurs Y840010 ein Platz frei geworden ist
und schickt in dem Fall eine Push-Nachricht über ntfy aufs Handy.

Läuft ohne zusätzliche Pakete (nur Python-Standardbibliothek).
"""
import html as htmllib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

URL = (
    "https://www.mvhs.de/kurse/kultur-kunst-kreativitaet/theater/impro-theater/"
    "improvisationstheater-fuer-anfaenger-innen-460-C-Y840010"
)

# Solange dieser Button-Text auf der Seite steht, ist der Kurs noch voll.
WAIT_TEXT = "Auf die Interessentenliste eintragen"

# Kommt auf der echten Kursseite immer vor (Kursnummer). Fehlt er, ist es
# vermutlich eine Fehler-/Überlastungsseite -> dann KEIN Alarm.
SANITY_TEXT = "Y840010"

# Nur zwischen 07:00 und 22:59 Uhr (Berliner Zeit) prüfen.
START_HOUR = 7
END_HOUR = 23

NTFY_SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh")


def send(title, message, priority=5, tags=None):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("FEHLER: NTFY_TOPIC ist nicht gesetzt (GitHub-Secret fehlt?).")
        sys.exit(1)
    payload = {
        "topic": topic,
        "title": title,
        "message": message,
        "priority": priority,  # 5 = dringend (klingelt/vibriert am stärksten)
        "tags": tags or [],
        "click": URL,  # Antippen der Nachricht öffnet direkt die Kursseite
    }
    req = urllib.request.Request(
        NTFY_SERVER,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        print("ntfy-Antwort:", resp.status)


def fetch():
    req = urllib.request.Request(
        URL,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept-Language": "de-DE,de;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status != 200:
                print("Unerwarteter Status:", resp.status)
                return None
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print("Seite nicht erreichbar (evtl. überlastet):", exc)
        return None


def main():
    if os.environ.get("TEST_NOTIFY") == "1":
        send(
            "Test: Impro-Wächter läuft",
            "Wenn du das liest, funktionieren GitHub und ntfy. "
            "Du bekommst Bescheid, sobald ein Platz frei wird.",
            priority=3,
            tags=["white_check_mark"],
        )
        return 0

    now = datetime.now(ZoneInfo("Europe/Berlin"))
    if not os.environ.get("SKIP_TIME_CHECK") and not (START_HOUR <= now.hour < END_HOUR):
        print(f"{now:%H:%M} Uhr: außerhalb {START_HOUR}-{END_HOUR} Uhr, nichts zu tun.")
        return 0

    page = fetch()
    if page is None:
        return 0  # kein Alarm bei Fehlern, nächster Versuch in 5 Minuten

    page = htmllib.unescape(page)

    if SANITY_TEXT not in page:
        print("Seite sieht anders aus als erwartet (Fehlerseite?) - ignoriere.")
        return 0

    if WAIT_TEXT in page:
        print(f"{now:%H:%M} Uhr: noch kein Platz frei.")
        return 0

    print("Button 'Interessentenliste' ist weg -> Alarm!")
    send(
        "Impro-Kurs: Platz frei?!",
        "Der Button 'Auf die Interessentenliste eintragen' ist von der Seite "
        "verschwunden. Vermutlich ist ein Platz frei - schnell anmelden!",
        priority=5,
        tags=["rotating_light", "performing_arts"],
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
