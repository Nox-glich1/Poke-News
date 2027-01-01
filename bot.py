# Holt Event-Details von LeekDuck und gleicht sie mit ScrapedDuck ab.
import json, re, time, datetime as dt, urllib.robotparser
import requests
from bs4 import BeautifulSoup

FEED = "https://raw.githubusercontent.com/bigfoott/ScrapedDuck/data/events.min.json"
OUT = "event-details.json"
UA = {"User-Agent": "PokeNews-Bot (https://nox-glich1.github.io/Poke-News/)"}

def get(url):
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    r.encoding = "utf-8"
    return r.text

def clean(text):
    return " ".join(text.split())  # macht auch aus \xa0 ein normales Leerzeichen

def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    section, spawns, bonuses = "", {}, []
    for el in soup.find_all(["h1", "h2", "li", "img"]):
        if el.name == "h2":
            section = (el.get("id") or el.get_text()).strip().lower()
        elif el.name == "li" and ("spawn" in section or "encounter" in section):
            img = el.find("img", src=re.compile("pokemon_icons"))
            if img:
                m = re.search(r"(?:pm|pokemon_icon_)(\d+)", img["src"])
                if m:
                    spawns.setdefault(int(m[1]), clean(el.get_text(" ")))
        elif el.name == "img" and "/events/bonuses/" in el.get("src", ""):
            text = clean(el.parent.get_text(" "))
            if 3 < len(text) < 200 and text not in bonuses:
                bonuses.append(text)
    h1 = soup.find("h1")
    return (clean(h1.get_text()) if h1 else ""), [[i, n] for i, n in spawns.items()], bonuses, clean(soup.get_text(" "))

def check(event, title, text):
    problems = []
    if title.casefold() != clean(event["name"]).casefold():
        problems.append(f"Titel weicht ab: {title!r}")
    start = dt.datetime.fromisoformat(event["start"].replace("Z", "+00:00"))
    # Weltweit gleiche Zeiten (mit Z) werden auf der Seite anders dargestellt
    if not event["start"].endswith("Z") and f"{start:%B} {start.day}, {start.year}" not in text:
        problems.append(f"Startdatum {start:%d.%m.%Y} steht nicht auf der Seite")
    return problems

def main():
    rules = urllib.robotparser.RobotFileParser()
    r = requests.get("https://leekduck.com/robots.txt", headers=UA, timeout=30)
    if r.status_code not in (200, 404):
        raise SystemExit(f"robots.txt nicht lesbar ({r.status_code}), Abbruch")
    rules.parse(r.text.splitlines() if r.ok else [])
    try:
        with open(OUT, encoding="utf-8") as f:
            data = json.load(f)["events"]
    except (FileNotFoundError, ValueError, KeyError):
        data = {}
    now = dt.datetime.now()
    events = [e for e in json.loads(get(FEED))
              if e.get("link", "").startswith("https://leekduck.com/")
              and e.get("end") and now.isoformat() < e["end"]
              and e.get("start") and e["start"] < (now + dt.timedelta(days=30)).isoformat()]
    result, report = {}, []
    for e in events:
        name = e["name"]
        try:
            if not rules.can_fetch(UA["User-Agent"], e["link"]):
                raise ValueError("robots.txt verbietet den Abruf")
            time.sleep(3)  # Server schonen
            title, spawns, bonuses, text = parse(get(e["link"]))
            problems = check(e, title, text)
            report += [f"{name}: {p}" for p in problems]
            if problems or not (spawns or bonuses):
                raise ValueError("nicht übernommen")
            result[name] = {"spawns": spawns, "neu": bonuses, "quelle": e["link"]}
        except Exception as error:
            report.append(f"{name}: {error}")
            if name in data:
                result[name] = data[name]  # alten Stand behalten
    if not result:
        raise SystemExit("Nichts Brauchbares gefunden, alte Datei bleibt\n" + "\n".join(report))
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"events": result, "bericht": report}, f, ensure_ascii=False, indent=1)
    print(f"{len(result)} Events gespeichert", *report, sep="\n")

if __name__ == "__main__":
    main()
