#!/usr/bin/env python3
"""opps-radar: free daily collector for hackathons, competitions, conferences, forums, CFPs and grants.
Stdlib only, no API keys. Edit QUERIES / TOPICS / score() to tune. Run: python3 bot.py
"""
import csv, json, os, re, urllib.parse, urllib.request
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

YEAR = datetime.now(timezone.utc).year
UA = {"User-Agent": "Mozilla/5.0 (compatible; opps-radar/1.0)"}
TIMEOUT = 25


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read().decode("utf-8", "ignore")


def clean(s, n=220):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", s).strip()[:n]


def ev(title, url, when="", where="", prize="-", kind="", source=""):
    return dict(title=clean(title), url=url, when=clean(when, 70), where=clean(where, 70),
                prize=clean(prize, 50), kind=kind, source=source)


# ---------- 1. Devpost: global hackathons (open + upcoming) ----------
def devpost():
    for status in ("open", "upcoming"):
        for page in range(1, 5):
            try:
                hs = json.loads(get("https://devpost.com/api/hackathons?status[]=" + status + "&page=" + str(page))).get("hackathons", [])
            except Exception:
                break
            if not hs:
                break
            for h in hs:
                yield ev(h.get("title", ""), h.get("url", ""), h.get("submission_period_dates", ""),
                         (h.get("displayed_location") or {}).get("location", "Online"),
                         h.get("prize_amount", ""), "hackathon", "devpost")


# ---------- 2. confs.tech: conferences + call-for-papers deadlines ----------
TOPICS = ["general", "ai", "ml", "data", "big-data", "cloud", "devops", "security", "api",
          "python", "javascript", "rust", "ios", "android", "php", "ruby", "dotnet",
          "networking", "testing", "opensource"]


def confs():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for topic in TOPICS:
        try:
            arr = json.loads(get("https://raw.githubusercontent.com/tech-conferences/conference-data/main/conferences/%d/%s.json" % (YEAR, topic)))
        except Exception:
            continue
        for c in arr:
            if (c.get("endDate") or "") < today:
                continue
            place = "%s, %s" % (c.get("city", ""), c.get("country", ""))
            dates = "%s -> %s" % (c.get("startDate", ""), c.get("endDate", ""))
            yield ev(c.get("name", ""), c.get("url", ""), dates, place, "-", "conference", "confs.tech")
            if c.get("cfpEndDate") and c.get("cfpEndDate") >= today:
                yield ev("CFP closes: " + c.get("name", ""), c.get("cfpUrl") or c.get("url", ""),
                         "CFP " + c.get("cfpEndDate", ""), place, "-", "cfp", "confs.tech-cfp")


# ---------- 3. WikiCFP: academic calls for papers ----------
def wikicfp():
    try:
        root = ET.fromstring(get("https://www.wikicfp.com/cfp/rss"))
    except Exception:
        return
    for it in root.iter("item"):
        yield ev(it.findtext("title", ""), it.findtext("link", ""), "", "", "-", "cfp", "wikicfp")


# ---------- 4. Luma: meetups, summits, forums worldwide (keyword filtered) ----------
LUMA_KEEP = re.compile(r"hack|ai\b|ml\b|data|science|research|startup|tech|summit|forum|conference|competition|challenge|robot|space|climate|health|quantum|biotech|code", re.I)


def luma():
    try:
        d = json.loads(get("https://api.lu.ma/discover/get-paginated-events?period=future&limit=50"))
    except Exception:
        return
    for row in d.get("entries", []):
        e = row.get("event") or {}
        name = e.get("name", "")
        if not LUMA_KEEP.search(name):
            continue
        geo = e.get("geo_address_info") or {}
        where = geo.get("city_state") or geo.get("city") or ("Online" if e.get("location_type") == "online" else "")
        yield ev(name, "https://lu.ma/" + (e.get("url") or ""), (e.get("start_at") or "")[:16].replace("T", " "), where, "-", "event", "luma")


# ---------- 5. MLH: student hackathons worldwide ----------
def mlh():
    try:
        h = get("https://www.mlh.com/seasons/%d/events" % YEAR)
    except Exception:
        return
    for m in re.finditer(r'<a[^>]+href="(https://[^"]+utm_source=mlh[^"]+)"[^>]*>(.*?)</a>', h, re.S):
        label = clean(m.group(2), 120)
        if label:
            yield ev(label, m.group(1).split("&utm_campaign")[0], "", "", "-", "hackathon", "mlh")


# ---------- 6. AIcrowd: research / ML challenges ----------
def aicrowd():
    try:
        h = get("https://www.aicrowd.com/challenges")
    except Exception:
        return
    for u in sorted(set(re.findall(r'href="(https://www\.aicrowd\.com/challenges/[a-z0-9][a-z0-9-]+)"', h)))[:60]:
        yield ev(u.rsplit("/", 1)[-1].replace("-", " ").title(), u, "", "", "-", "competition", "aicrowd")


# ---------- 7. DrivenData: social-impact data science competitions ----------
def drivendata():
    try:
        h = get("https://www.drivendata.org/competitions/")
    except Exception:
        return
    for m in re.finditer(r'href="(https://www\.drivendata\.org/competitions/\d+/[a-z0-9-]+/)"', h):
        yield ev(m.group(1).rstrip("/").rsplit("/", 1)[-1].replace("-", " ").title(), m.group(1), "", "Online", "-", "competition", "drivendata")


# ---------- 8. Google News RSS: KSA + global (the KSA engine) ----------
QUERIES_AR = ["هاكاثون", "مسابقة علمية", "مؤتمر تقني", "منتدى", "ملتقى", "قمة", "جائزة", "أولمبياد", "ابتكار"]
QUERIES_EN = ["hackathon", "science competition students", "student conference call for papers",
              "tech forum summit", "research grant competition", "innovation challenge prize", "olympiad"]


def gnews():
    for lang, qs in (("ar", QUERIES_AR), ("en", QUERIES_EN)):
        for q in qs:
            u = ("https://news.google.com/rss/search?hl=%s&gl=SA&ceid=SA:%s&q=" % (lang, lang)) + urllib.parse.quote(q + " when:21d")
            try:
                root = ET.fromstring(get(u))
            except Exception:
                continue
            for it in root.iter("item"):
                yield ev((it.findtext("title") or "").rsplit(" - ", 1)[0], it.findtext("link", ""),
                         (it.findtext("pubDate") or "")[5:16], "news", "-", "", "google-news")


KIND = [("hackathon", r"hackath|هاكاثون|hackaton|hack day"),
        ("competition", r"competition|challenge|contest|award|prize|olympiad|مسابق|جائزة|أولمبياد|تحدي|datathon|kaggle"),
        ("cfp", r"cfp|call for papers|paper submission"),
        ("grant", r"grant|fellowship|scholarship|fully funded|منحة|تمويل"),
        ("conference", r"conference|summit|congress|symposium|expo|forum|مؤتمر|قمة|ملتقى|منتدى")]

KSA = re.compile(r"saudi|ksa|riyadh|jeddah|dammam|khobar|neom|kaust|kfupm|misk|tuwaiq|sdaia|mawhiba|kacst|السعود|الرياض|جدة|الدمام|نيوم|العلا", re.I)
FREE = re.compile(r"free|fully funded|grant|prize|\$|sar|مجان|تمويل|جوائز", re.I)


def kind_of(e):
    if e["kind"]:
        return e["kind"]
    for k, rx in KIND:
        if re.search(rx, e["title"], re.I):
            return k
    return "event"


def score(e):
    t = " ".join(str(e.get(k, "")) for k in ("title", "where", "prize"))
    s = 0
    if KSA.search(t):
        s += 3
    if FREE.search(t):
        s += 1
    if e["kind"] in ("hackathon", "competition", "cfp"):
        s += 1
    return s


LABELS = {"hackathon": "Hackathons", "competition": "Competitions and challenges",
          "conference": "Conferences and forums", "cfp": "Calls for papers",
          "grant": "Grants and funding", "event": "Events and meetups"}


def main():
    seen = set(json.load(open("seen.json"))) if os.path.exists("seen.json") else set()
    rows = []
    sources = [("devpost", devpost), ("confs", confs), ("wikicfp", wikicfp), ("luma", luma),
               ("mlh", mlh), ("aicrowd", aicrowd), ("drivendata", drivendata), ("gnews", gnews)]
    for name, fn in sources:
        try:
            for e in fn():
                u = e["url"]
                if not u or not e["title"]:
                    continue
                key = u.split("?")[0].rstrip("/").lower()
                if key in seen:
                    continue
                seen.add(key)
                e["kind"] = kind_of(e)
                e["score"] = score(e)
                rows.append(e)
        except Exception as ex:
            print("source failed:", name, ex)
    rows.sort(key=lambda r: (-r["score"], r["when"]))
    json.dump(sorted(seen)[-12000:], open("seen.json", "w"))

    cols = ["score", "kind", "title", "when", "where", "prize", "source", "url"]
    with open("events.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    now = datetime.now(timezone.utc)
    md = ["# opps-radar — %s (%d new)" % (now.strftime("%Y-%m-%d"), len(rows)), ""]
    for k, label in LABELS.items():
        group = [r for r in rows if r["kind"] == k][:20]
        if not group:
            continue
        md.append("## " + label)
        for r in group:
            flag = "🇸🇦 " if KSA.search(r["title"] + " " + r["where"] + " " + r["prize"]) else ""
            md.append("- %s[%s](%s) — %s · %s · %s" % (flag, r["title"], r["url"], r["when"] or "-", r["where"] or "-", r["source"]))
        md.append("")
    open("digest.md", "w", encoding="utf-8").write("\n".join(md))

    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tok and chat and rows:
        top = [r for r in rows if r["score"] >= 3][:12] or rows[:12]
        text = "\n".join("%s %s — %s\n%s" % ("[KSA]" if KSA.search(r["title"] + " " + r["where"]) else "-", r["title"][:90], r["when"] or "-", r["url"]) for r in top)
        data = urllib.parse.urlencode({"chat_id": chat, "text": text[:3900], "disable_web_page_preview": "true"}).encode()
        try:
            urllib.request.urlopen(urllib.request.Request("https://api.telegram.org/bot" + tok + "/sendMessage", data=data, headers=UA), timeout=25)
        except Exception as ex:
            print("telegram failed:", ex)
    print("new:", len(rows))


if __name__ == "__main__":
    main()
