"""SantaDoggy - auto-reply to every comment.
Facebook: public reply with the product link.  Instagram: public reply "link in bio".
Runs every 10 min on GitHub Actions. Needs 1 secret: PAGE_TOKEN (system-user token). Page ID is built in."""
import os, json, random, urllib.request, urllib.parse
from datetime import datetime, timezone
# only answer comments written AFTER this moment (old ones were answered by hand)
START = datetime(2026, 11, 28, 10, 35, tzinfo=timezone.utc)
def is_new(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z") >= START
    except Exception:
        return False

PAGE_ID = os.environ.get("PAGE_ID") or "1450197154841884"
TOKEN = os.environ["PAGE_TOKEN"]
LINK = "https://santadoggy.com/products/reindeer-antler-hood"
REPLIES = [
    f"Here you go 🦌🐶 {LINK}",
    f"Here's the link 🎄🦌 {LINK}",
    f"Get yours here 🐶🦌 {LINK}",
]
G = "https://graph.facebook.com/v21.0/"
MAX = 20   # max replies per platform per run (spreads out viral spikes, avoids spam flags)

def get(path, **p):
    p["access_token"] = TOKEN
    with urllib.request.urlopen(G + path + "?" + urllib.parse.urlencode(p), timeout=30) as r:
        return json.load(r)

def post(path, **p):
    p["access_token"] = TOKEN
    req = urllib.request.Request(G + path, data=urllib.parse.urlencode(p).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

# swap the system-user token for the Page's own token so replies post AS the Page
try:
    TOKEN = get(PAGE_ID, fields="access_token").get("access_token") or TOKEN
except Exception as e:
    print("page token swap failed, using system token:", e)

replied = 0
posts = get(f"{PAGE_ID}/posts", fields="id", limit=100).get("data", [])   # last 100 posts/reels
for p in posts:
    comments = get(f"{p['id']}/comments", fields="id,from,created_time,comments.limit(25){from}",
                   filter="toplevel", order="reverse_chronological", limit=100).get("data", [])
    for c in comments:
        if replied >= MAX:
            break
        if not is_new(c.get("created_time", "")):
            continue                                   # old comment
        if (c.get("from") or {}).get("id") == PAGE_ID:
            continue                                   # our own comment
        sub = (c.get("comments") or {}).get("data", [])
        if any((s.get("from") or {}).get("id") == PAGE_ID for s in sub):
            continue                                   # already replied
        try:
            post(f"{c['id']}/comments", message=random.choice(REPLIES))
            replied += 1
        except Exception as e:
            print("skip", c["id"], e)
print("facebook: replied to", replied, "comments")

# ---------------- Instagram ----------------
IG_REPLIES = [
    "Link in our bio 🦌🐶",
    "Get yours at the link in our bio 🎄🦌",
    "It's in our bio 🐶🦌 link at the top!",
]
ig = (get(PAGE_ID, fields="instagram_business_account").get("instagram_business_account") or {}).get("id")
ig_replied = 0
if ig:
    media = get(f"{ig}/media", fields="id", limit=50).get("data", [])   # last 50 reels/posts
    for m in media:
        comments = get(f"{m['id']}/comments", fields="id,username,timestamp,replies{username}", limit=100).get("data", [])
        for c in comments:
            if ig_replied >= MAX:
                break
            if not is_new(c.get("timestamp", "")):
                continue                               # old comment
            if c.get("username") == "santadoggy.co":
                continue
            reps = (c.get("replies") or {}).get("data", [])
            if any(r.get("username") == "santadoggy.co" for r in reps):
                continue                               # already answered
            try:
                post(f"{c['id']}/replies", message=random.choice(IG_REPLIES))
                ig_replied += 1
            except Exception as e:
                print("ig skip", c["id"], e)
print("instagram: replied to", ig_replied, "comments")
