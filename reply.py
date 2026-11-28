"""SantaDoggy - like + reply to every NEW comment.
Facebook: like the comment + public reply with the product link.
Instagram: like the comment + public reply "@user hi, link is in bio".
Each GitHub run keeps checking every 90 s for ~25 min, so with the 10-min schedule
there's almost no gap. Needs 1 secret: PAGE_TOKEN (system-user token)."""
import os, json, random, time, urllib.request, urllib.parse
from datetime import datetime, timezone

PAGE_ID = os.environ.get("PAGE_ID") or "1450197154841884"
TOKEN = os.environ["PAGE_TOKEN"]
LINK = "https://santadoggy.com/products/reindeer-antler-hood"
G = "https://graph.facebook.com/v21.0/"
MAX = 20          # max replies per platform per check (avoids spam flags on viral spikes)
LOOP_MIN = 25     # how long one run keeps checking
EVERY_S = 90      # seconds between checks
# only answer comments written AFTER this moment (old ones were answered by hand)
START = datetime(2026, 11, 28, 10, 35, tzinfo=timezone.utc)

def ig_reply(u):
    return random.choice([
        f"@{u} hi, link is in bio 🦌",
        f"@{u} hi! link is in bio 🎄",
        f"@{u} hey, link is in bio 🐶",
    ])

def fb_reply(name):
    hi = f"Hi {name.split()[0]}" if name else "Hi"
    return random.choice([
        f"{hi}, here's the link 🦌 {LINK}",
        f"{hi}! Here you go 🎄 {LINK}",
        f"{hi}, link is here 🐶 {LINK}",
    ])

def is_new(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z") >= START
    except Exception:
        return False

def get(path, **p):
    p["access_token"] = TOKEN
    with urllib.request.urlopen(G + path + "?" + urllib.parse.urlencode(p), timeout=30) as r:
        return json.load(r)

def post(path, **p):
    p["access_token"] = TOKEN
    req = urllib.request.Request(G + path, data=urllib.parse.urlencode(p).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def err(e):
    try:
        return e.read().decode()[:300]
    except Exception:
        return str(e)

# swap the system-user token for the Page's own token so replies post AS the Page
try:
    TOKEN = get(PAGE_ID, fields="access_token").get("access_token") or TOKEN
except Exception as e:
    print("page token swap failed, using system token:", err(e))

IG = (get(PAGE_ID, fields="instagram_business_account").get("instagram_business_account") or {}).get("id")
done = set()   # comment ids handled during this run

def facebook():
    n = 0
    for p in get(f"{PAGE_ID}/posts", fields="id", limit=100).get("data", []):
        cs = get(f"{p['id']}/comments", fields="id,from,created_time,comments.limit(25){from}",
                 filter="toplevel", order="reverse_chronological", limit=100).get("data", [])
        for c in cs:
            if n >= MAX: return n
            if c["id"] in done or not is_new(c.get("created_time", "")): continue
            frm = c.get("from") or {}
            if frm.get("id") == PAGE_ID: continue
            if any((s.get("from") or {}).get("id") == PAGE_ID for s in (c.get("comments") or {}).get("data", [])):
                done.add(c["id"]); continue
            try: post(f"{c['id']}/likes")
            except Exception as e: print("fb like failed", c["id"], err(e))
            try:
                post(f"{c['id']}/comments", message=fb_reply(frm.get("name", "")))
                n += 1; done.add(c["id"])
            except Exception as e: print("fb reply failed", c["id"], err(e))
    return n

def instagram():
    n = 0
    if not IG: return 0
    for m in get(f"{IG}/media", fields="id", limit=50).get("data", []):
        cs = get(f"{m['id']}/comments", fields="id,username,timestamp,replies{username}", limit=100).get("data", [])
        for c in cs:
            if n >= MAX: return n
            u = c.get("username", "")
            if c["id"] in done or not is_new(c.get("timestamp", "")) or u == "santadoggy.co": continue
            if any(r.get("username") == "santadoggy.co" for r in (c.get("replies") or {}).get("data", [])):
                done.add(c["id"]); continue
            try: post(f"{IG}/likes", comment_id=c["id"])
            except Exception as e: print("ig like failed", c["id"], err(e))
            try:
                post(f"{c['id']}/replies", message=ig_reply(u))
                n += 1; done.add(c["id"])
            except Exception as e: print("ig reply failed", c["id"], err(e))
    return n

end = time.time() + LOOP_MIN * 60
while True:
    t = datetime.now().strftime("%H:%M")
    try: f = facebook()
    except Exception as e: f = 0; print("fb check failed", err(e))
    try: i = instagram()
    except Exception as e: i = 0; print("ig check failed", err(e))
    print(f"{t}  facebook: {f} replied | instagram: {i} replied", flush=True)
    if time.time() + EVERY_S > end: break
    time.sleep(EVERY_S)
