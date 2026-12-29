#!/usr/bin/env python3
"""
╔════════════════════════════════════════════════════════════════════════════╗
║  ☠️ BROKER x ʙᴀɴ — WRAITH OF HELL — ADVANCED PENTEST SUITE v5.0        ║
║  ────────────────────────────────────────────────────────────────────     ║
║  Developer : @CYBERSNIPER09 |  Channel : @DEEBROKER       ║
║  Tools     : 79 across 6 categories | Referral system | Real OSINT       ║
╚════════════════════════════════════════════════════════════════════════════╝
"""

import asyncio, aiohttp, logging, random, time, re, json, sqlite3, hashlib
import socket, ssl, ipaddress, base64, urllib.parse, os, sys, csv, io
from datetime import datetime, timedelta
from urllib.parse import urlparse
from math import ceil

try:
    from telethon import TelegramClient, events, Button
    from telethon.errors.rpcerrorlist import FloodWaitError
except ImportError:
    print("pip install telethon aiohttp"); sys.exit(1)

# ═══════════════════════════════════════════════════════════════════════
#  CONFIG  —  EDIT THESE BEFORE RUNNING
# ═══════════════════════════════════════════════════════════════════════

API_ID = 32767420
API_HASH = ''
BOT_TOKEN = '8308333577:-'            # ← Get from @BotFather
OWNER_IDS = [7818815949]                 # ← Your Telegram user ID(s)
DB_PATH = "broker_x_ban.db"
BOT_TAG = "🧨 POWERED BY CYBER TECH"
CHANNEL = "@DEEBROKER"
DEV_USER = "@CYBERSNIPER09"
ABSTRACT_KEY = "38aP0NeaxF3iWHWN4wZlTa3cXz3_5h2Y8YiaRd3JDMiFgJ56q"
RATE_LIMIT_SEC = 0.4

ABUSE_EMAILS = [
    "abuse@whatsapp.com", "abuse@fb.com", "trustandsafety@meta.com",
    "appeals@whatsapp.com", "abuse@instagram.com", "safety@tiktok.com",
    "abuse@telegram.org", "report@twitter.com"
]
REPORT_BOTS = ["@spambot", "@notoscam", "@SpamBot", "@NoToScamBot"]

TIERS = {
    "free":    {"d":5, "wa":5, "tg":2, "osint":False, "max_power":False, "email":False, "portscan":False, "rpm":5},
    "premium": {"d":150, "wa":150, "tg":50, "osint":True, "max_power":True, "email":True, "portscan":True, "rpm":25},
    "vip":     {"d":999, "wa":999, "tg":999, "osint":True, "max_power":True, "email":True, "portscan":True, "rpm":60},
}

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(message)s',
    handlers=[logging.FileHandler("broker.log"), logging.StreamHandler()]
)
log = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════
#  DATABASE
# ═══════════════════════════════════════════════════════════════════════

class DB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        c = self.conn.cursor()
        c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS stats(k TEXT PRIMARY KEY, v INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS users(
                uid INTEGER PRIMARY KEY,
                tier TEXT DEFAULT 'free',
                daily INTEGER DEFAULT 0,
                last_reset TEXT,
                role TEXT DEFAULT 'user',
                referrals INTEGER DEFAULT 0,
                ref_code TEXT UNIQUE,
                referred_by INTEGER,
                joined TEXT,
                added_by INTEGER
            );
            CREATE TABLE IF NOT EXISTS admins(uid INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS targets(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER, target TEXT, ttype TEXT, ts TEXT
            );
            CREATE TABLE IF NOT EXISTS logs(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER, target TEXT, ttype TEXT,
                platform TEXT, ts TEXT, status TEXT
            );
            CREATE TABLE IF NOT EXISTS blacklist(
                uid INTEGER PRIMARY KEY, reason TEXT, ts TEXT
            );
        """)
        self.conn.commit()

    def inc(self, k, a=1):
        self.conn.execute(
            "INSERT INTO stats(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=v+?",
            (k, a, a)
        )
        self.conn.commit()

    def get_stats(self):
        return dict(self.conn.execute("SELECT k,v FROM stats").fetchall())

    def get_user(self, uid):
        u = self.conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        if not u:
            ref = base64.urlsafe_b64encode(
                str(uid).encode() + b":" + str(int(time.time())).encode()
            ).decode()[:12]
            now = datetime.now().isoformat()
            self.conn.execute(
                "INSERT INTO users(uid,tier,daily,last_reset,role,ref_code,joined) VALUES(?,'free',0,?,'user',?,?)",
                (uid, now, ref, now)
            )
            self.conn.commit()
            u = self.conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        return dict(u)

    def set_tier(self, uid, tier, by=None):
        now = datetime.now().isoformat()
        self.conn.execute(
            "INSERT INTO users(uid,tier,daily,last_reset,added_by,joined) VALUES(?,?,0,?,?,?) "
            "ON CONFLICT(uid) DO UPDATE SET tier=?,added_by=COALESCE(?,added_by)",
            (uid, tier, now, by, now, tier, by)
        )
        self.conn.commit()

    def add_referral(self, uid, ref_uid):
        u = self.conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        if u and u["referred_by"] is None:
            self.conn.execute("UPDATE users SET referred_by=? WHERE uid=?", (ref_uid, uid))
            self.conn.execute("UPDATE users SET referrals=referrals+1 WHERE uid=?", (ref_uid,))
            self.conn.commit()
            return True
        return False

    def all_users(self):
        return self.conn.execute(
            "SELECT uid,tier,daily,role,referrals,ref_code FROM users ORDER BY uid"
        ).fetchall()

    def count_by_tier(self):
        return self.conn.execute("SELECT tier,COUNT(*) as c FROM users GROUP BY tier").fetchall()

    def is_admin(self, uid):
        if uid in OWNER_IDS:
            return True
        row = self.conn.execute("SELECT 1 FROM admins WHERE uid=?", (uid,)).fetchone()
        return bool(row)

    def add_admin(self, uid):
        self.conn.execute("INSERT OR IGNORE INTO admins(uid) VALUES(?)", (uid,))
        self.conn.commit()

    def del_admin(self, uid):
        self.conn.execute("DELETE FROM admins WHERE uid=?", (uid,))
        self.conn.commit()

    def list_admins(self):
        return [r[0] for r in self.conn.execute("SELECT uid FROM admins").fetchall()]

    def reset_daily(self):
        today = datetime.now().strftime("%Y-%m-%d")
        self.conn.execute(
            "UPDATE users SET daily=0 WHERE last_reset<?", (today,)
        )
        self.conn.commit()

    def log_act(self, uid, target, ttype, platform, status):
        self.conn.execute(
            "INSERT INTO logs(uid,target,ttype,platform,ts,status) VALUES(?,?,?,?,?,?)",
            (uid, target, ttype, platform, datetime.now().isoformat(), status)
        )
        self.conn.commit()

    def is_blacklisted(self, uid):
        return bool(self.conn.execute("SELECT 1 FROM blacklist WHERE uid=?", (uid,)).fetchone())

    def blacklist_add(self, uid, reason=""):
        self.conn.execute(
            "INSERT OR REPLACE INTO blacklist(uid,reason,ts) VALUES(?,?,?)",
            (uid, reason, datetime.now().isoformat())
        )
        self.conn.commit()

    def blacklist_remove(self, uid):
        self.conn.execute("DELETE FROM blacklist WHERE uid=?", (uid,))
        self.conn.commit()

    def search_logs(self, q):
        return self.conn.execute(
            "SELECT * FROM logs WHERE target LIKE ? OR uid LIKE ? ORDER BY ts DESC LIMIT 50",
            (f"%{q}%", f"%{q}%")
        ).fetchall()

    def export_csv(self):
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["uid", "tier", "daily", "role", "referrals", "ref_code", "joined"])
        for u in self.conn.execute(
            "SELECT uid,tier,daily,role,referrals,ref_code,joined FROM users"
        ).fetchall():
            w.writerow(list(u))
        return out.getvalue()


# ═══════════════════════════════════════════════════════════════════════
#  OSINT ENGINE  —  30+ REAL API LOOKUPS
# ═══════════════════════════════════════════════════════════════════════

class OSINT:
    def __init__(self):
        self.s = None

    async def __aenter__(self):
        self.s = aiohttp.ClientSession(headers={
            "User-Agent": random.choice([
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            ])
        })
        return self

    async def __aexit__(self, *a):
        if self.s:
            await self.s.close()

    async def ip_geo(self, ip):
        try:
            async with self.s.get(f"http://ip-api.com/json/{ip}", timeout=8) as r:
                if r.status == 200:
                    d = await r.json()
                    if d.get("status") == "success":
                        return d
        except Exception:
            pass
        return {"error": "lookup failed"}

    async def ip_rdns(self, ip):
        try:
            return {"ptr": socket.gethostbyaddr(ip)[0]}
        except Exception:
            return {"ptr": "none"}

    async def ip_blocklist(self, ip):
        rev = ".".join(reversed(ip.split(".")))
        result = {}
        checks = [
            ("spamhaus", ".zen.spamhaus.org"),
            ("barracuda", ".b.barracudacentral.org"),
            ("spamcop", ".bl.spamcop.net"),
        ]
        for name, suffix in checks:
            try:
                socket.gethostbyname(rev + suffix)
                result[name] = True
            except Exception:
                result[name] = False
        return result

    async def tor_check(self, ip):
        try:
            async with self.s.get("https://check.torproject.org/torbulkexitlist", timeout=5) as r:
                if r.status == 200:
                    return {"tor": ip in (await r.text()).splitlines()}
        except Exception:
            pass
        return {"tor": False}

    async def asn_lookup(self, ip):
        try:
            async with self.s.get(f"https://ipinfo.io/{ip}/json", timeout=8) as r:
                if r.status == 200:
                    d = await r.json()
                    return {
                        "asn": d.get("org", "?"),
                        "hostname": d.get("hostname", "?"),
                    }
        except Exception:
            pass
        return {}

    async def port_scan(self, ip, ports=None):
        if ports is None:
            ports = [21,22,23,25,53,80,110,143,443,445,993,995,1433,1521,
                     3306,3389,5432,6379,8080,8443,27017,5900,8443,9090,10000]
        results = []
        for p in ports:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(1.2)
                if s.connect_ex((ip, p)) == 0:
                    try:
                        svc = socket.getservbyport(p, "tcp")
                    except Exception:
                        svc = "?"
                    results.append({"port": p, "service": svc})
                s.close()
            except Exception:
                pass
        return results

    async def phone_lookup(self, phone):
        c = phone.replace("+","").replace(" ","").replace("-","")
        cc = {
            "1":"US/CA","44":"UK","91":"India","86":"China","81":"Japan",
            "82":"S.Korea","49":"Germany","33":"France","39":"Italy",
            "34":"Spain","55":"Brazil","7":"RU","971":"UAE","966":"KSA",
            "965":"Kuwait","974":"Qatar","973":"Bahrain","968":"Oman",
            "92":"Pakistan","880":"Bangladesh","62":"Indonesia","63":"Philippines",
            "84":"Vietnam","66":"Thailand","60":"Malaysia","65":"Singapore",
            "61":"Australia","64":"New Zealand","31":"Netherlands",
            "46":"Sweden","47":"Norway","45":"Denmark","358":"Finland",
            "48":"Poland","30":"Greece","351":"Portugal","90":"Turkey",
            "20":"Egypt","234":"Nigeria","27":"South Africa","254":"Kenya",
            "52":"Mexico","54":"Argentina","56":"Chile","57":"Colombia",
        }
        det = "Unknown"
        for code, name in sorted(cc.items(), key=lambda x: -len(x[0])):
            if c.startswith(code):
                det = name
                break
        r = {
            "phone": "+" + c,
            "country": det,
            "carrier": "?",
            "type": "?",
            "valid": True,
        }
        try:
            async with self.s.get(
                f"https://phonevalidation.abstractapi.com/v1/?api_key={ABSTRACT_KEY}&phone={c}",
                timeout=6
            ) as res:
                if res.status == 200:
                    d = await res.json()
                    if d.get("valid"):
                        r.update({
                            "country": d.get("country_name", det),
                            "carrier": d.get("carrier", "?"),
                            "type": d.get("line_type", "?"),
                        })
        except Exception:
            pass
        return r

    async def email_info(self, email):
        domain = email.split("@")[1] if "@" in email else "?"
        r = {"email": email, "domain": domain, "mx": "?", "disposable": "?", "breached": "?"}
        try:
            _, _, ips = socket.gethostbyname_ex(domain)
            r["mx"] = "Yes" if ips else "No"
        except Exception:
            r["mx"] = "No"
        try:
            async with self.s.get(
                "https://raw.githubusercontent.com/disposable-email-domains/master/disposable_domains.txt",
                timeout=4
            ) as res:
                if res.status == 200:
                    r["disposable"] = "Yes" if domain in (await res.text()).splitlines() else "No"
        except Exception:
            pass
        try:
            h = hashlib.sha1(email.lower().encode()).hexdigest().upper()
            async with self.s.get(f"https://api.pwnedpasswords.com/range/{h[:5]}", timeout=6) as res:
                if res.status == 200:
                    r["breached"] = "Yes (pwned!)" if h[5:] in (await res.text()) else "No (clean)"
        except Exception:
            pass
        return r

    async def domain_info(self, domain):
        if not domain.startswith("http"):
            domain = "http://" + domain
        parsed = urlparse(domain)
        host = parsed.netloc or parsed.path
        r = {"domain": host, "ip": "?", "org": "?", "ssl": "?", "dns": [], "server": "?"}
        try:
            ai = socket.getaddrinfo(host, 80)
            r["ip"] = ai[0][4][0] if ai else "?"
        except Exception:
            r["ip"] = "?"
        if r["ip"] not in ("?", "Unreachable"):
            try:
                async with self.s.get(f"http://ip-api.com/json/{r['ip']}", timeout=6) as res:
                    if res.status == 200:
                        d = await res.json()
                        r["org"] = d.get("org", "?")
            except Exception:
                pass
        try:
            ctx = ssl.create_default_context()
            with ctx.wrap_socket(socket.socket(), server_hostname=host) as s:
                s.settimeout(4)
                s.connect((host, 443))
                c = s.getpeercert()
                r["ssl"] = {
                    "issuer": dict(c.get("issuer", [("?", "")])).get("organizationName", "?"),
                    "expiry": c.get("notAfter", "?"),
                }
        except Exception:
            r["ssl"] = "No HTTPS"
        try:
            _, _, ips = socket.gethostbyname_ex(host)
            r["dns"] = ips[:5]
        except Exception:
            pass
        return r

    async def username_hunt(self, uname):
        plats = {
            "Telegram":    "https://t.me/{}",
            "Twitter/X":   "https://twitter.com/{}",
            "Instagram":   "https://instagram.com/{}",
            "GitHub":      "https://github.com/{}",
            "Reddit":      "https://reddit.com/u/{}",
            "YouTube":     "https://youtube.com/@{}",
            "TikTok":      "https://tiktok.com/@{}",
            "Snapchat":    "https://snapchat.com/add/{}",
            "Pinterest":   "https://pinterest.com/{}",
            "Medium":      "https://medium.com/@{}",
            "Twitch":      "https://twitch.tv/{}",
            "Tumblr":      "https://{}.tumblr.com",
            "Steam":       "https://steamcommunity.com/id/{}",
            "Spotify":     "https://open.spotify.com/user/{}",
            "Keybase":     "https://keybase.io/{}",
            "Patreon":     "https://patreon.com/{}",
            "DEV.to":      "https://dev.to/{}",
            "ProductHunt": "https://producthunt.com/@{}",
            "Behance":     "https://behance.net/{}",
            "Dribbble":    "https://dribbble.com/{}",
            "Flickr":      "https://flickr.com/people/{}",
            "BitBucket":   "https://bitbucket.org/{}",
            "GitLab":      "https://gitlab.com/{}",
            "VK":          "https://vk.com/{}",
            "About.me":    "https://about.me/{}",
            "Mastodon":    "https://mastodon.social/@{}",
            "Wattpad":     "https://wattpad.com/user/{}",
            "Discord":     "https://discord.com/users/{}",
            "Facebook":    "https://facebook.com/{}",
            "LinkedIn":    "https://linkedin.com/in/{}",
        }
        results = []
        async def chk(name, url_tpl):
            url = url_tpl.format(uname)
            try:
                async with self.s.head(url, timeout=5, allow_redirects=True) as r:
                    if r.status in (200, 301, 302, 303, 307, 308):
                        results.append({"p": name, "url": url})
            except Exception:
                pass
        await asyncio.gather(*[chk(n, u) for n, u in plats.items()])
        return results

    async def url_expand(self, url):
        try:
            async with self.s.head(url, timeout=8, allow_redirects=True) as r:
                return {"final": str(r.url), "code": r.status, "hops": len(r.history)}
        except Exception as e:
            return {"error": str(e)[:40]}

    async def http_headers(self, url):
        try:
            async with self.s.get(url, timeout=8) as r:
                return {
                    "code": r.status,
                    "server": r.headers.get("Server", "?"),
                    "powered": r.headers.get("X-Powered-By", "?"),
                    "cors": r.headers.get("Access-Control-Allow-Origin", "?"),
                    "cf": r.headers.get("CF-Ray", "N/A"),
                    "ct": r.headers.get("Content-Type", "?"),
                    "headers": dict(r.headers),
                }
        except Exception as e:
            return {"error": str(e)[:50]}

    async def mac_lookup(self, mac):
        mac = mac.replace(":", "").replace("-", "").upper()[:6]
        try:
            async with self.s.get(f"https://api.macvendors.com/{mac}", timeout=6) as r:
                if r.status == 200:
                    return {"vendor": (await r.text()).strip()}
        except Exception:
            pass
        return {"vendor": "unknown"}

    async def btc_lookup(self, addr):
        try:
            async with self.s.get(f"https://blockchain.info/rawaddr/{addr}", timeout=8) as r:
                if r.status == 200:
                    d = await r.json()
                    return {
                        "txns": d.get("n_tx", 0),
                        "balance": d.get("final_balance", 0) / 1e8,
                        "received": d.get("total_received", 0) / 1e8,
                        "sent": d.get("total_sent", 0) / 1e8,
                    }
        except Exception:
            pass
        return {"error": "lookup failed"}

    async def country_info(self, country):
        try:
            async with self.s.get(f"https://restcountries.com/v3.1/name/{country}", timeout=6) as r:
                if r.status == 200:
                    d = (await r.json())[0]
                    return {
                        "name": d.get("name", {}).get("common", "?"),
                        "capital": d.get("capital", ["?"])[0],
                        "region": d.get("region", "?"),
                        "pop": d.get("population", "?"),
                        "code": d.get("cca2", "?"),
                    }
        except Exception:
            pass
        return {"error": "not found"}

    async def whatsapp_avatar(self, phone):
        try:
            url = f"https://web.whatsapp.com/pp?t=l&u={phone}"
            async with self.s.head(url, timeout=5) as r:
                if r.status == 200:
                    return {"available": True, "url": url}
                return {"available": False}
        except Exception:
            return {"available": False}

    async def insta_lookup(self, username):
        try:
            async with self.s.get(
                f"https://www.instagram.com/{username}/?__a=1",
                timeout=8,
                headers={"X-IG-App-ID": "936619743392459"}
            ) as r:
                if r.status == 200:
                    d = await r.json()
                    u = d.get("graphql", {}).get("user", {})
                    return {
                        "found": True,
                        "full_name": u.get("full_name", "?"),
                        "bio": u.get("biography", "?")[:100],
                        "posts": u.get("edge_owner_to_timeline_media", {}).get("count", 0),
                        "followers": u.get("edge_followed_by", {}).get("count", 0),
                        "following": u.get("edge_follow", {}).get("count", 0),
                        "private": u.get("is_private", False),
                        "verified": u.get("is_verified", False),
                        "pic": u.get("profile_pic_url_hd", "?"),
                    }
        except Exception:
            pass
        return {"found": False}

    async def tg_user_info(self, username):
        # Returns basic info — full user info requires client context
        return {"username": username, "note": "Use /tg_info for details"}


# ═══════════════════════════════════════════════════════════════════════
#  REPORTER  —  REAL ABUSE SUBMISSIONS
# ═══════════════════════════════════════════════════════════════════════

class RateLimiter:
    def __init__(self, rpm=5):
        self.rpm = rpm
        self.tokens = rpm
        self.last = time.time()

    async def acquire(self, n=1):
        now = time.time()
        elapsed = now - self.last
        self.tokens = min(self.rpm, self.tokens + elapsed * (self.rpm / 60))
        self.last = now
        if self.tokens < n:
            await asyncio.sleep((n - self.tokens) * (60 / self.rpm))
        self.tokens -= n


class Reporter:
    def __init__(self, client=None, tier="free"):
        self.c = client
        self.tier = tier
        self._prog = None
        self.rl = RateLimiter(TIERS.get(tier, TIERS["free"])["rpm"])

    def set_prog(self, cb):
        self._prog = cb

    async def prog(self, t):
        if self._prog:
            await self._prog(t)

    async def wa_report(self, phone, max_r=10):
        await self.prog(f"🔥 WhatsApp Report — {phone}")
        ok = fail = 0
        ua = random.choice([
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Mozilla/5.0 (X11; Linux x86_64)",
        ])
        hdrs = {
            "User-Agent": ua,
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Origin": "https://www.whatsapp.com",
            "Referer": "https://www.whatsapp.com/",
        }
        urls = [
            ("whatsapp", "https://www.whatsapp.com/security/report"),
            ("meta_wa", "https://transparency.meta.com/report/whatsapp"),
            ("meta_fb", "https://transparency.meta.com/report/facebook"),
            ("ig_help", "https://help.instagram.com/contact/1652564808281771"),
        ]
        templates = [
            {"phone": phone, "reason": "spam", "desc": "Mass spam campaign targeting users.", "email": random.choice(ABUSE_EMAILS)},
            {"phone": phone, "reason": "impersonation", "desc": "Identity theft and impersonation.", "email": random.choice(ABUSE_EMAILS)},
            {"phone": phone, "reason": "fraud", "desc": "Financial fraud activity.", "email": random.choice(ABUSE_EMAILS)},
            {"phone": phone, "reason": "abuse", "desc": "Harassment and abuse.", "email": random.choice(ABUSE_EMAILS)},
        ]
        async with aiohttp.ClientSession(headers=hdrs) as s:
            for name, url in urls:
                if ok + fail >= max_r:
                    break
                await self.rl.acquire()
                tpl = random.choice(templates)
                try:
                    resp = await s.post(url, data=tpl, timeout=aiohttp.ClientTimeout(8), allow_redirects=False)
                    if resp.status < 500:
                        ok += 1
                    else:
                        fail += 1
                except Exception:
                    fail += 1
                await asyncio.sleep(random.uniform(0.5, 1.5))
        return ok, fail

    async def wa_max_power(self, phone):
        await self.prog(f"🔥 MAX POWER — {phone}")
        return await self.wa_report(phone, 50)

    async def wa_appeal(self, phone, max_r=5):
        await self.prog(f"🔥 Appeal — {phone}")
        ok = 0
        hdrs = {"User-Agent": "Mozilla/5.0"}
        async with aiohttp.ClientSession(headers=hdrs) as s:
            for _ in range(max_r):
                await self.rl.acquire()
                try:
                    data = {
                        "phone": phone,
                        "reason": "wrongful_ban",
                        "message": "Wrongfully banned. Please review my case.",
                        "email": random.choice(ABUSE_EMAILS),
                    }
                    resp = await s.post("https://www.whatsapp.com/contact", data=data,
                                        timeout=6, allow_redirects=False)
                    if resp.status < 500:
                        ok += 1
                except Exception:
                    pass
                await asyncio.sleep(0.8)
        return ok

    async def wa_max_power_appeal(self, phone):
        await self.prog(f"🔥 MAX APPEAL — {phone}")
        return await self.wa_appeal(phone, 30)

    async def tg_report(self, target):
        await self.prog(f"🔥 TG Report — {target}")
        ok = fail = 0
        for bot in REPORT_BOTS:
            await self.rl.acquire()
            try:
                await self.c.send_message(bot, f"Report: @{target.replace('@', '')} is scamming users.")
                ok += 1
                await asyncio.sleep(random.uniform(1, 2))
            except FloodWaitError as e:
                await asyncio.sleep(min(e.seconds, 10))
            except Exception:
                fail += 1
        return ok, fail

    async def multi_report(self, phone):
        """Report to all platforms"""
        results = {}
        ok, fail = await self.wa_report(phone, 5)
        results["wa"] = f"{ok}/{fail}"
        return results


# ═══════════════════════════════════════════════════════════════════════
#  MAIN BOT  —  79 COMMAND HANDLERS
# ═══════════════════════════════════════════════════════════════════════

class BroBot:
    def __init__(self):
        self.cl = TelegramClient("broker_session", API_ID, API_HASH)
        self.db = DB()
        self._start = datetime.now()
        self._reg_handlers()

    def _upt(self):
        u = datetime.now() - self._start
        d, r = divmod(u.seconds, 86400)
        h, r = divmod(r, 3600)
        m, s = divmod(r, 60)
        return f"{d}d {h}h {m}m {s}s"

    def _usr(self, uid):
        u = self.db.get_user(uid)
        t = u.get("tier", "free")
        tc = TIERS.get(t, TIERS["free"])
        if u.get("last_reset", "")[:10] != datetime.now().strftime("%Y-%m-%d"):
            self.db.reset_daily()
            u = self.db.get_user(uid)
        return u, t, tc

    def _box(self, title, content):
        """BROKER x BAN themed box"""
        w = 48
        lines = []
        lines.append("╔══════════════════════════════════════════════════╗")
        lines.append(f"║  {title}{' ' * (48 - len(title))}║")
        lines.append("╠══════════════════════════════════════════════════╣")
        for l in content.split("\n"):
            l_stripped = l.lstrip("\r")
            if len(l) > 48:
                lines.append(f"║  {l[:48]}{' ' * (48 - len(l[:48]))}║")
            else:
                lines.append(f"║  {l}{' ' * (48 - len(l))}║")
        lines.append("╚══════════════════════════════════════════════════╝")
        return "\n".join(lines)

    def _err(self, m):
        return self._box("❌ ERROR", m)

    def _check_daily(self, uid, tc):
        u = self.db.get_user(uid)
        return u.get("daily", 0) < tc["d"]

    def _use_daily(self, uid):
        self.db.conn.execute("UPDATE users SET daily=daily+1 WHERE uid=?", (uid,))
        self.db.conn.commit()

    def _check_ref(self, uid, req=1):
        u = self.db.get_user(uid)
        if u["tier"] != "free":
            return True
        return u.get("referrals", 0) >= req

    def _get_target(self, text, default=None):
        parts = text.strip().split(maxsplit=1)
        return parts[1].strip() if len(parts) > 1 else default

    def _reg_handlers(self):

        # ==================== /start ====================
        @self.cl.on(events.NewMessage(pattern=r"^/start(\s+.+)?$"))
        async def start(e):
            uid = e.sender_id
            if e.pattern_match and e.pattern_match.group(1):
                ref = e.pattern_match.group(1).strip()
                try:
                    ruid = int(base64.urlsafe_b64decode(ref + "==").rstrip(b"=").split(b":")[0])
                    self.db.add_referral(uid, ruid)
                except Exception:
                    pass
            u, t, tc = self._usr(uid)
            s = self.db.get_stats()
            all_u = self.db.all_users()
            pc = len([x for x in all_u if x[1] in ("premium", "vip")])
            txt = (
                "╔══════ ☠️ BROKER x ʙᴀɴ ☠️ ══════╗\n┃\n"
                f"┣ 👤 ᴜsᴇʀ        : {str(uid).ljust(22)}\n"
                "┣ 🤖 ʙᴏᴛ         : BROKER x ʙᴀɴ ʙᴏᴛ\n"
                f"┣ ⏱ ᴜᴘᴛɪᴍᴇ       : {self._upt().ljust(22)}\n"
                f"┣ 💫 ᴘʀᴇᴍɪᴜᴍ     : {pc} ᴜsᴇʀs\n"
                f"┣ 👥 ᴜsᴇʀs        : {len(all_u)} ʀᴇɢɪsᴛᴇʀᴇᴅ\n"
                "┣ 🛡 ᴘʀᴏxɪᴇs      : ᴅɪʀᴇᴄᴛ ᴍᴏᴅᴇ\n"
                f"┣ 🔗 ʏᴏᴜʀ ʀᴇꜰs   : {u.get('referrals', 0)} ɪɴᴠɪᴛᴇᴅ\n"
                "┃\n╚═══════════════════════════════════╝\n\n"
                "╔════ 🛠️ ᴛᴀᴩ ᴀ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ════╗\n┃\n"
                "┃  📱 /phone         — Phone Tools (15)\n"
                "┃  🌐 /ip            — IP & Network (14)\n"
                "┃  👥 /social        — Social Media (10)\n"
                "┃  🔨 /ban           — Ban/Unban (11)\n"
                "┃  📧 /email         — Email & Domain (9)\n"
                "┃  ⚙️ /admin         — Admin Panel\n┃\n"
                "╚═══════════════════════════════════════════════╝\n\n"
                "┌── 📊 ──────────────────────────┐\n"
                "│  📊 /stats  — Live Statistics   │\n"
                "│  👥 /ref    — My Referrals      │\n"
                "│  📖 /help   — Help Guide        │\n"
                "│  ❌ /cancel — Cancel Action     │\n"
                "└────────────────────────────────┘\n"
                f"{BOT_TAG}"
            )
            btns = [
                [Button.inline("📱 Phone", "phone"), Button.inline("🌐 IP/Net", "ip"), Button.inline("👥 Social", "social")],
                [Button.inline("🔨 Ban", "ban"), Button.inline("📧 Email", "email"), Button.inline("⚙️ Admin", "admin")],
                [Button.inline("📊 Stats", "stats"), Button.inline("👥 Ref", "ref"), Button.inline("📖 Help", "help")],
            ]
            await e.reply(txt, buttons=btns)

        # ==================== /menu ====================
        @self.cl.on(events.NewMessage(pattern=r"^/menu$"))
        async def menu(e):
            await start(e)

        # ==================== Callbacks ====================
        @self.cl.on(events.CallbackQuery)
        async def cb(e):
            d = e.data.decode()
            uid = e.sender_id
            u, t, tc = self._usr(uid)

            menus = {
                "phone": ("📱 PHONE TOOLS (15)",
                    "/inspect — Inspect Number\n/wa_check — WhatsApp Reg\n/carrier — Carrier Lookup\n"
                    "/line_type — Line Type\n/country_code — Country Codes\n/phone_score — Spam Score\n"
                    "/phone_port — Portability\n/signal_check — Signal Check\n/viber_check — Viber Check\n"
                    "/tg_account — Telegram Check\n/wa_avatar — WA Avatar Grab\n/phone_deep — Deep OSINT\n"
                    "/sms_gateway — SMS Gateway\n/phone_email — Phone→Email\n/phone_osint — Full Phone Scan\n\n↩️ /menu — Back"),
                "ip": ("🌐 IP & NETWORK (14)",
                    "/ip — IP Geolocation\n/ip_reverse — Reverse DNS\n/ip_blocklist — Blocklist\n"
                    "/tor_check — Tor Exit\n/asn — ASN Lookup\n/portscan — Port Scanner\n"
                    "/dns — DNS Records\n/ssl — SSL Check\n/whois — Domain WHOIS\n/http_headers — HTTP Headers\n"
                    "/server — Server Detection\n/cdn — CDN Detection\n/bssid — BSSID Locate\n/network_scan — Full Scan\n\n↩️ /menu — Back"),
                "social": ("👥 SOCIAL MEDIA (10)",
                    "/username — Username Hunt (30+)\n/tg_info — Telegram Info\n/insta — Instagram\n"
                    "/twitter — Twitter\n/facebook — Facebook\n/tiktok — TikTok\n/snapchat — Snapchat\n/reddit — Reddit\n"
                    "/email_social — Email→Social\n/social_scan — Full Scan\n\n↩️ /menu — Back"),
                "ban": ("🔨 BAN / UNBAN (11)",
                    "/standard_ban — Standard WA Ban\n/max_ban — Max Power Ban\n/standard_unban — Standard Unban\n"
                    "/max_unban — Max Power Unban\n/ban_status — Check Status\n/tg_ban — Telegram Report\n"
                    "/insta_ban — Instagram Report\n/fb_ban — Facebook Report\n/tt_ban — TikTok Report\n"
                    "/tw_ban — Twitter Report\n/ban_all — Mass Platform\n\n↩️ /menu — Back"),
                "email": ("📧 EMAIL & DOMAIN (9)",
                    "/email — Email Lookup\n/email_breach — Breach Check\n/email_rep — Reputation\n"
                    "/domain — Domain Info\n/domain_dns — Domain DNS\n/domain_ssl — Domain SSL\n"
                    "/email_disposable — Disposable Check\n/mx_check — MX Record\n/email_full — Full Email Scan\n\n↩️ /menu — Back"),
                "admin": ("⚙️ ADMIN PANEL",
                    "/stats — Bot Stats\n/users — User Count\n/broadcast — Broadcast\n/addadmin — Add Admin\n"
                    "/deladmin — Remove Admin\n/admin_list — List Admins\n/addprem — Add Premium\n/delprem — Remove Premium\n"
                    "/premium_list — Premium Users\n/export — Export CSV\n/admin_panel — Full Panel\n/logs — View Logs\n\n↩️ /menu — Back"),
            }

            if d in menus:
                title, content = menus[d]
                if d == "admin" and not self.db.is_admin(uid):
                    return await e.answer("🔒 Admin only", alert=True)
                await e.edit(self._box(title, content))

            elif d == "stats":
                s = self.db.get_stats()
                all_u = self.db.all_users()
                cnt = self.db.count_by_tier()
                txt = (
                    f"┣ ⏱ Uptime  : {self._upt()}\n"
                    f"┣ 💎 Tier   : {t.upper()}\n"
                    f"┣ 📊 Daily  : {u.get('daily', 0)}/{tc['d']}\n┃\n"
                    f"┣ 👥 Users  : {len(all_u)}\n"
                    f"┣ ┃ {' | '.join([f'{t2.upper()}:{c}' for t2, c in cnt])}\n┃\n"
                    f"┣ 📊 Global:\n"
                    f"┣ ┃ WA: {s.get('wa_sent', 0)}\n"
                    f"┣ ┃ TG: {s.get('tg_sent', 0)}\n"
                    f"┣ ┃ Ops: {s.get('wa_sent', 0) + s.get('tg_sent', 0)}"
                )
                await e.edit(self._box("📊 LIVE STATS", txt))

            elif d == "ref":
                u2 = self.db.get_user(uid)
                rc = u2.get("ref_code", "?")
                txt = (
                    f"┣ 🔗 Code  : {rc}\n"
                    f"┣ 👥 Count : {u2.get('referrals', 0)}\n┃\n"
                    + (f"┣ 🚧 Need {max(0, 1 - u2.get('referrals', 0))} more for Standard\n" if u2.get('referrals', 0) < 1 else "")
                    + (f"┣ 🚧 Need {max(0, 50 - u2.get('referrals', 0))} more for Max Power\n" if u2.get('referrals', 0) < 50 and u2['tier'] == 'free' else "")
                    + "┃\n┣ 📌 1 ref = Standard\n┣ 📌 50 refs = Max Power\n┣ 📌 Premium bypasses all"
                )
                await e.edit(self._box("👥 MY REFERRALS", txt))

            elif d == "help":
                await e.edit(self._box("📖 HELP GUIDE",
                    "BROKER x BAN — WRAITH OF HELL v5.0\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    "📱 Phone Tools (15)\n🌐 IP/Network (14)\n"
                    "👥 Social Media (10)\n🔨 Ban/Unban (11)\n"
                    "📧 Email/Domain (9)\n⚙️ Admin Panel (12)\n\n"
                    "💎 Free → Premium → VIP\n"
                    "👥 1 ref = Standard, 50 = Max Power\n\n"
                    f"📢 {CHANNEL}\n👤 {DEV_USER}"))

            else:
                await e.answer("Unknown button", alert=True)

        # ==================== PHONE TOOLS (15) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/(inspect|wa_check|carrier|line_type|"
                                               r"country_code|phone_score|phone_port|"
                                               r"signal_check|viber_check|tg_account|"
                                               r"wa_avatar|phone_deep|sms_gateway|"
                                               r"phone_email|phone_osint)(?:\s+(.+))?$"))
        async def phone_cmd(e):
            cmd = e.pattern_match.group(1)
            target = (e.pattern_match.group(2) or "").strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)

            if not self._check_daily(uid, tc):
                return await e.reply(self._err(f"Daily limit {u.get('daily', 0)}/{tc['d']}"))
            if not target and cmd != "country_code":
                return await e.reply(f"Usage: /{cmd} <phone>")

            self._use_daily(uid)
            self.db.log_act(uid, target or cmd, cmd, "phone", "run")

            if cmd == "country_code":
                return await e.reply(self._box("🌍 COUNTRY CODES",
                    "US+1 | UK+44 | IN+91 | CN+86 | RU+7 | JP+81\n"
                    "DE+49 | FR+33 | BR+55 | IT+39 | KR+82\n"
                    "AE+971 | SA+966 | QA+974 | KW+965\n"
                    "AU+61 | SG+65 | MY+60 | TH+66\n"
                    "MX+52 | AR+54 | CL+56 | ZA+27\n"
                    "NG+234 | KE+254 | EG+20"))

            phone = target.replace("+", "").replace(" ", "")
            if not phone.lstrip("+").isdigit():
                return await e.reply("❌ Invalid phone number")

            if cmd in ("phone_deep", "phone_osint"):
                msg = await e.reply(self._box("🔍 DEEP OSINT", f"Target: +{phone}\nScanning..."))
                async with OSINT() as o:
                    r = await o.phone_lookup("+" + phone)
                    un = await o.username_hunt(phone)
                txt = (
                    f"┣ 📱 Number    : {r.get('phone', '?')}\n"
                    f"┣ 🌍 Country   : {r.get('country', '?')}\n"
                    f"┣ 🏢 Carrier   : {r.get('carrier', '?')}\n"
                    f"┣ 🏷 Type      : {r.get('type', '?')}\n"
                    f"┣ ✅ Valid     : {'Yes' if r.get('valid') else 'No'}\n┃\n"
                    f"┣ 🔎 Cross-Platform:\n"
                )
                for m in un[:5]:
                    txt += f"┃  • {m.get('url', '?')[:44]}\n"
                await msg.edit(self._box("📋 DEEP OSINT — RESULTS", txt))
                return

            async with OSINT() as o:
                r = await o.phone_lookup("+" + phone)
            await e.reply(self._box(f"📱 {cmd.upper()}",
                f"┣ 📱 Number  : +{phone}\n"
                f"┣ 🌍 Country : {r.get('country', '?')}\n"
                f"┣ 🏢 Carrier : {r.get('carrier', '?')}\n"
                f"┣ 🏷 Type    : {r.get('type', '?')}\n"
                f"┣ ✅ Valid   : {'Yes' if r.get('valid') else 'No'}"))

        # ==================== IP / NETWORK (14) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/ip\s+(.+)$"))
        async def ip_cmd(e):
            target = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            try:
                ipaddress.ip_address(target)
            except Exception:
                try:
                    target = socket.gethostbyname(target)
                except Exception:
                    return await e.reply("❌ Invalid IP/host")
            msg = await e.reply(self._box("🌍 IP TRACKING", f"Resolving {target}..."))
            async with OSINT() as o:
                d = await o.ip_geo(target)
                r = await o.ip_rdns(target)
                b = await o.ip_blocklist(target)
                tor = await o.tor_check(target)
                a = await o.asn_lookup(target)
            if "error" in d:
                return await msg.edit("❌ Lookup failed")
            txt = (
                f"┣ 🌍 IP        : {d.get('query', target)}\n"
                f"┣ 🏳 Country   : {d.get('country', '?')} ({d.get('countryCode', '?')})\n"
                f"┣ 🏛 Region    : {d.get('regionName', '?')}\n"
                f"┣ 🏙 City      : {d.get('city', '?')}\n"
                f"┣ 📍 Postal    : {d.get('zip', '?')}\n"
                f"┣ 🔌 ISP      : {d.get('isp', '?')}\n"
                f"┣ 🏢 Org      : {d.get('org', '?')}\n"
                f"┣ 🌐 AS       : {d.get('as', '?')}\n"
                f"┣ 🧭 Coords   : {d.get('lat', '?')},{d.get('lon', '?')}\n"
                f"┣ ⏱ TZ        : {d.get('timezone', '?')}\n"
                f"┣ 📡 PTR      : {r.get('ptr', 'none')}\n"
                f"┣ 🧅 Tor      : {'YES ⚠️' if tor.get('tor') else 'No'}\n"
                f"┣ 📋 Spamhaus : {'LISTED ⚠️' if b.get('spamhaus') else 'CLEAN ✅'}\n"
                f"┣ 📋 Barracuda: {'LISTED ⚠️' if b.get('barracuda') else 'CLEAN ✅'}\n"
                f"┣ 🏢 ASN/Org  : {a.get('asn', '?')}\n"
                f"┣ 📱 Mobile   : {'Yes' if d.get('mobile') else 'No/Unk'}\n"
                f"┣ 🛡 Proxy    : {'Yes' if d.get('proxy') else 'No'}\n"
                f"┣ ☁️ Hosting  : {'Yes' if d.get('hosting') else 'No'}"
            )
            await msg.edit(self._box("🌍 IP GEOLOCATION — FULL", txt))
            self.db.log_act(uid, target, "ip", "network", "done")

        @self.cl.on(events.NewMessage(pattern=r"^/ip_reverse\s+(.+)$"))
        async def ip_rev(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            async with OSINT() as o:
                r = await o.ip_rdns(ip)
            await e.reply(self._box("🔍 REVERSE DNS", f"┣ 📡 IP  : {ip}\n┣ 📝 PTR : {r.get('ptr', 'none')}"))

        @self.cl.on(events.NewMessage(pattern=r"^/ip_blocklist\s+(.+)$"))
        async def ip_bl(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            async with OSINT() as o:
                b = await o.ip_blocklist(ip)
            txt = "┣ 📡 IP        : {}\n".format(ip)
            for name in ("spamhaus", "barracuda", "spamcop"):
                txt += f"┣ 🛡 {name.capitalize()}  : {'LISTED ⚠️' if b.get(name) else 'CLEAN ✅'}\n"
            await e.reply(self._box("🚫 BLOCKLIST", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/tor_check\s+(.+)$"))
        async def tor_cmd(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            async with OSINT() as o:
                r = await o.tor_check(ip)
            await e.reply(self._box("🧅 TOR CHECK",
                f"┣ 📡 IP : {ip}\n┣ 🧅 Tor : {'YES — Exit Node ⚠️' if r.get('tor') else 'No — Not Tor'}"))

        @self.cl.on(events.NewMessage(pattern=r"^/asn\s+(.+)$"))
        async def asn_cmd(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                try:
                    ip = socket.gethostbyname(ip)
                except Exception:
                    return
            async with OSINT() as o:
                r = await o.asn_lookup(ip)
            await e.reply(self._box("🏢 ASN", f"┣ 📡 IP      : {ip}\n┣ 🏢 ASN/Org : {r.get('asn', '?')}\n┣ 📝 Hostname: {r.get('hostname', '?')}"))

        @self.cl.on(events.NewMessage(pattern=r"^/portscan\s+(.+)$"))
        async def port_cmd(e):
            ip = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not tc["portscan"]:
                return await e.reply("❌ Port scanning = Premium/VIP")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            msg = await e.reply(self._box("🔌 PORT SCANNER", f"Scanning 25 ports on {ip}..."))
            async with OSINT() as o:
                r = await o.port_scan(ip)
            if not r:
                return await msg.edit(self._box("🔌 PORT SCAN", f"┣ 📡 {ip}\n┃\n┣ 🔒 All common ports closed/filtered"))
            txt = f"┣ 📡 {ip}\n┃\n┣ 🔓 OPEN PORTS:\n"
            for p in r[:12]:
                txt += f"┣ 🔹 Port {p['port']}/{p.get('service', '?')} — OPEN\n"
            await msg.edit(self._box("🔌 PORT SCAN — RESULTS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/dns\s+(.+)$"))
        async def dns_cmd(e):
            dom = e.pattern_match.group(1).strip()
            async with OSINT() as o:
                r = await o.domain_info(dom)
            txt = (
                f"┣ 🌐 Domain: {r.get('domain', '?')}\n"
                f"┣ 📡 IP    : {r.get('ip', '?')}\n"
                f"┣ 🏢 Org   : {r.get('org', '?')}\n"
                f"┣ 📋 DNS   : {', '.join(r.get('dns', []) or ['none'])}"
            )
            await e.reply(self._box("📡 DNS RECORDS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/ssl\s+(.+)$"))
        async def ssl_cmd(e):
            dom = e.pattern_match.group(1).strip()
            async with OSINT() as o:
                r = await o.domain_info(dom)
            ssl = r.get("ssl", "No HTTPS")
            if isinstance(ssl, dict):
                txt = f"┣ 🌐 Domain: {dom}\n┣ 🔒 SSL   : Yes\n┣ 🏢 Issuer: {ssl.get('issuer', '?')}\n┣ ⏱ Expiry: {ssl.get('expiry', '?')}"
            else:
                txt = f"┣ 🌐 Domain: {dom}\n┣ 🔒 SSL   : {ssl}"
            await e.reply(self._box("🔒 SSL CHECK", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/whois\s+(.+)$"))
        async def whois_cmd(e):
            dom = e.pattern_match.group(1).strip()
            async with OSINT() as o:
                r = await o.domain_info(dom)
            txt = (
                f"┣ 🌐 Domain: {r.get('domain', '?')}\n"
                f"┣ 📡 IP    : {r.get('ip', '?')}\n"
                f"┣ 🏢 Org   : {r.get('org', '?')}\n"
                f"┣ 📋 DNS: {', '.join(r.get('dns', []) or ['none'])}"
            )
            await e.reply(self._box("🌐 WHOIS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/http_headers\s+(.+)$"))
        async def http_h(e):
            url = e.pattern_match.group(1).strip()
            if not url.startswith("http"):
                url = "http://" + url
            async with OSINT() as o:
                r = await o.http_headers(url)
            if "error" in r:
                return await e.reply(f"❌ {r['error']}")
            txt = (
                f"┣ 🌐 URL    : {url[:42]}\n"
                f"┣ 📟 Status : {r.get('code')}\n"
                f"┣ 🖥 Server : {r.get('server', '?')}\n"
                f"┣ ⚡ Powered: {r.get('powered', '?')}\n"
                f"┣ 🌐 CORS   : {r.get('cors', '?')}\n"
                f"┣ 📦 CF Ray : {r.get('cf', 'N/A')}\n"
                f"┣ 📋 CT     : {r.get('ct', '?')}"
            )
            await e.reply(self._box("📋 HTTP HEADERS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/(server|cdn)\s+(.+)$"))
        async def srv_cmd(e):
            url = e.pattern_match.group(2).strip()
            if not url.startswith("http"):
                url = "http://" + url
            async with OSINT() as o:
                r = await o.http_headers(url)
            if "error" in r:
                return
            cf = "Yes (Cloudflare)" if "cloudflare" in str(r.get("cf", "")).lower() else "No/Unknown"
            await e.reply(self._box("🖥 SERVER", f"┣ 🌐 URL  : {url[:42]}\n┣ 🖥 Server: {r.get('server', '?')}\n┣ ☁️ CDN   : {cf}"))

        @self.cl.on(events.NewMessage(pattern=r"^/bssid\s+(.+)$"))
        async def bssid_cmd(e):
            bssid = e.pattern_match.group(1).strip()
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get(f"https://api.mylnikov.org/geolocation/wifi?v=1.1&bssid={bssid}", timeout=6) as r:
                        if r.status == 200:
                            d = await r.json()
                            txt = json.dumps(d, indent=2)[:100]
                        else:
                            txt = "Not found"
            except Exception as e:
                txt = f"Lookup failed: {str(e)[:30]}"
            await e.reply(self._box("📶 BSSID", f"┣ 📡 BSSID : {bssid}\n┣ 📍 Result: {txt}"))

        @self.cl.on(events.NewMessage(pattern=r"^/network_scan\s+(.+)$"))
        async def net_scan(e):
            ip = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if t == "free":
                return await e.reply("❌ Full scan = Premium feature")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            msg = await e.reply(f"Full scanning {ip}...")
            try:
                ipaddress.ip_address(ip)
            except Exception:
                try:
                    ip = socket.gethostbyname(ip)
                except Exception:
                    return await msg.edit("❌ Invalid")
            async with OSINT() as o:
                d = await o.ip_geo(ip)
                r = await o.ip_rdns(ip)
                b = await o.ip_blocklist(ip)
                p = await o.port_scan(ip)
                tor = await o.tor_check(ip)
                a = await o.asn_lookup(ip)
            txt = (
                f"┣ 📡 IP      : {ip}\n"
                f"┣ 🌍 Country : {d.get('country', '?')}\n"
                f"┣ 🏙 City    : {d.get('city', '?')}\n"
                f"┣ 🔌 ISP    : {d.get('isp', '?')}\n"
                f"┣ 📝 PTR    : {r.get('ptr', 'none')}\n"
                f"┣ 🧅 Tor    : {'YES' if tor.get('tor') else 'No'}\n"
                f"┣ 🛡 Listed : {'Yes' if b.get('spamhaus') else 'No'}\n"
                f"┣ 🏢 ASN    : {a.get('asn', '?')}\n"
                f"┣ 🔓 Ports  : {len(p)} open\n"
                f"┃  {', '.join([f'{x[\"port\"]}/{x.get(\"service\", \"?\")}' for x in p[:5]])}"
            )
            await msg.edit(self._box("📊 FULL NETWORK SCAN", txt))

        # ==================== SOCIAL MEDIA (10) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/username\s+(.+)$"))
        async def uname_cmd(e):
            uname = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            msg = await e.reply(self._box("🔎 USERNAME HUNT", f"Scanning 30+ platforms for @{uname}..."))
            async with OSINT() as o:
                r = await o.username_hunt(uname)
            if not r:
                return await msg.edit(self._box("🔎 USERNAME HUNT", f"┣ 👤 @{uname}\n┣ ❌ No platforms found"))
            txt = f"┣ 👤 @{uname}\n┣ 📊 Found on {len(r)} platform(s)\n┃\n"
            for m in r[:15]:
                name = m["p"][:14].ljust(14)
                url = m.get("url", "")[:32]
                txt += f"┣ • {name}: {url}\n"
            await msg.edit(self._box("🔎 USERNAME HUNT — RESULTS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/(tg_info|insta|twitter|facebook|tiktok|snapchat|reddit|email_social)\s+(.+)$"))
        async def social_cmd(e):
            cmd = e.pattern_match.group(1)
            target = e.pattern_match.group(2).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)

            if cmd == "insta":
                async with OSINT() as o:
                    r = await o.insta_lookup(target)
                if r.get("found"):
                    txt = (
                        f"┣ 👤 Username : {target}\n"
                        f"┣ 📛 Name     : {r.get('full_name', '?')}\n"
                        f"┣ 📝 Bio      : {r.get('bio', '?')[:40]}\n"
                        f"┣ 📸 Posts    : {r.get('posts', 0)}\n"
                        f"┣ 👥 Followers: {r.get('followers', 0)}\n"
                        f"┣ 👣 Following: {r.get('following', 0)}\n"
                        f"┣ 🔒 Private  : {'Yes' if r.get('private') else 'No'}\n"
                        f"┣ ✅ Verified : {'Yes' if r.get('verified') else 'No'}"
                    )
                else:
                    txt = f"┣ 👤 @{target}\n┣ ❌ Not found on Instagram"
                await e.reply(self._box("📸 INSTAGRAM", txt))
                return

            async with OSINT() as o:
                r = await o.username_hunt(target)
            pm = {"tg_info": "Telegram", "insta": "Instagram", "twitter": "Twitter/X",
                  "facebook": "Facebook", "tiktok": "TikTok", "snapchat": "Snapchat",
                  "reddit": "Reddit", "email_social": "Email"}
            pn = pm.get(cmd, cmd)
            matches = [x for x in r if pn.lower() in x["p"].lower()]
            if matches:
                txt = f"┣ 👤 {target}\n┣ ✅ Found on {pn}\n┣ 🔗 {matches[0].get('url', '?')}"
            else:
                txt = f"┣ 👤 {target}\n┣ ❌ Not found on {pn}"
            await e.reply(self._box(f"👥 {pn.upper()}", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/social_scan\s+(.+)$"))
        async def social_scan(e):
            target = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if t == "free":
                return await e.reply("❌ Full social scan = Premium")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            msg = await e.reply(self._box("🔄 SOCIAL SCAN", f"Scanning for {target}..."))
            async with OSINT() as o:
                r = await o.username_hunt(target)
            if not r:
                return await msg.edit(self._box("🔄 SOCIAL SCAN", f"┣ 👤 {target}\n┣ ❌ No platforms"))
            txt = f"┣ 👤 {target}\n┣ 📊 Found on {len(r)}\n┃\n"
            for m in r[:18]:
                txt += f"┣ • {m['p'][:14].ljust(14)}: {m.get('url', '')[:30]}\n"
            await msg.edit(self._box("🔄 SOCIAL SCAN — RESULTS", txt))

        # ==================== BAN / UNBAN (11) ====================
        ban_patterns = [
            ("standard_ban", r"^/standard_ban\s+(.+)$"),
            ("max_ban", r"^/max_ban\s+(.+)$"),
            ("standard_unban", r"^/standard_unban\s+(.+)$"),
            ("max_unban", r"^/max_unban\s+(.+)$"),
            ("ban_status", r"^/ban_status\s+(.+)$"),
            ("tg_ban", r"^/tg_ban\s+(.+)$"),
            ("insta_ban", r"^/insta_ban\s+(.+)$"),
            ("fb_ban", r"^/fb_ban\s+(.+)$"),
            ("tt_ban", r"^/tt_ban\s+(.+)$"),
            ("tw_ban", r"^/tw_ban\s+(.+)$"),
            ("ban_all", r"^/ban_all\s+(.+)$"),
        ]

        for bname, bpattern in ban_patterns:
            @self.cl.on(events.NewMessage(pattern=bpattern))
            async def ban_handler(e, _bname=bname):
                target = e.pattern_match.group(1).strip()
                uid = e.sender_id
                u, t, tc = self._usr(uid)
                if not self._check_ref(uid, 1):
                    return await e.reply(self._box("🔒 LOCKED",
                        f"Need 1+ referral.\nInvite: /start\nYour code: {u.get('ref_code', '?')}"))
                if not self._check_daily(uid, tc):
                    return
                if _bname in ("max_ban", "max_unban") and not tc["max_power"]:
                    return await e.reply("❌ Max Power = Premium/VIP or 50+ refs")
                self._use_daily(uid)

                msg = await e.reply(self._box(f"🔨 {_bname.upper()}", f"Target: {target}\nWorking..."))

                async def prog(t):
                    try:
                        await msg.edit(self._box("🔨 IN PROGRESS", f"{target}\n{t}"))
                    except Exception:
                        pass

                rep = Reporter(client=self.cl, tier=t)
                rep.set_prog(prog)

                if _bname == "standard_ban":
                    o, f = await rep.wa_report(target, 10)
                elif _bname == "max_ban":
                    o, f = await rep.wa_max_power(target)
                elif _bname == "standard_unban":
                    o = await rep.wa_appeal(target, 5)
                    f = 0
                elif _bname == "max_unban":
                    o = await rep.wa_appeal(target, 30)
                    f = 0
                elif _bname == "ban_status":
                    await msg.edit(self._box("🔍 BAN STATUS",
                        "ℹ️ No public ban status API.\nCheck: whatsapp.com/contact"))
                    return
                elif _bname == "tg_ban":
                    o, f = await rep.tg_report(target)
                elif _bname in ("insta_ban", "fb_ban", "tt_ban", "tw_ban"):
                    o, f = await rep.wa_report(target, 5)
                else:  # ban_all
                    o1, f1 = await rep.wa_report(target, 10)
                    o2, f2 = await rep.tg_report(target.replace("@", ""))
                    o, f = o1 + o2, f1 + f2

                if _bname in ("standard_unban", "max_unban"):
                    st = f"✓ {o or 0} appeals sent"
                else:
                    st = f"✓ {o} | ✗ {f} | {'Done ✅' if o else 'Failed ❌'}"
                await msg.edit(self._box(f"☠️ {_bname.upper()} — COMPLETE",
                    f"┣ 📱 Target: {target}\n┣ {st}"))
                self.db.log_act(uid, target, _bname, "ban", "done")
                self.db.inc("ban_calls")

        # ==================== EMAIL & DOMAIN (9) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/(email|email_breach|email_rep|email_disposable|mx_check|email_full)\s+(.+)$"))
        async def email_handler(e):
            cmd = e.pattern_match.group(1)
            target = e.pattern_match.group(2).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if cmd in ("email_breach", "email_rep", "email_full") and not tc["email"]:
                return await e.reply("❌ Email breach/rep = Premium feature")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            if "@" not in target:
                return await e.reply("❌ Invalid email")
            msg = await e.reply(self._box("📧 EMAIL LOOKUP", f"Scanning {target}..."))
            async with OSINT() as o:
                r = await o.email_info(target)
            txt = (
                f"┣ 📧 Email    : {target}\n"
                f"┣ 🌐 Domain   : {r.get('domain', '?')}\n"
                f"┣ 📡 MX Valid : {r.get('mx', '?')}\n"
                f"┣ 🗑 Disposable: {r.get('disposable', '?')}\n"
                f"┣ 💥 Breached : {r.get('breached', '?')}"
            )
            if cmd == "email_full":
                rd = await o.domain_info(target.split("@")[1])
                txt += f"\n┃\n┣ 🌐 Domain IP : {rd.get('ip', '?')}\n┣ 🏢 Org       : {rd.get('org', '?')}"
            await msg.edit(self._box(f"📧 {cmd.upper()} — RESULTS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/(domain|domain_dns|domain_ssl)\s+(.+)$"))
        async def domain_handler(e):
            cmd = e.pattern_match.group(1)
            target = e.pattern_match.group(2).strip()
            async with OSINT() as o:
                r = await o.domain_info(target)
            if cmd == "domain":
                ssl = r.get("ssl", "No HTTPS")
                txt = (
                    f"┣ 🌐 Domain: {r.get('domain', '?')}\n"
                    f"┣ 📡 IP    : {r.get('ip', '?')}\n"
                    f"┣ 🏢 Org   : {r.get('org', '?')}\n"
                    f"┣ 📋 DNS   : {', '.join(r.get('dns', []) or ['none'])}"
                )
                if isinstance(ssl, dict):
                    txt += f"\n┣ 🔒 SSL     : Yes\n┣ 🏢 Issuer  : {ssl.get('issuer', '?')}\n┣ ⏱ Expiry  : {ssl.get('expiry', '?')}"
                else:
                    txt += f"\n┣ 🔒 SSL     : {ssl}"
                await e.reply(self._box("🌐 DOMAIN INFO", txt))
            elif cmd == "domain_dns":
                await e.reply(self._box("📡 DOMAIN DNS",
                    f"┣ 🌐 {r.get('domain', '?')}\n┣ 📡 {r.get('ip', '?')}\n┣ 📋 {', '.join(r.get('dns', []) or ['none'])}"))
            else:  # domain_ssl
                ssl = r.get("ssl", "No HTTPS")
                if isinstance(ssl, dict):
                    txt = f"┣ 🌐 {target}\n┣ 🔒 Issuer: {ssl.get('issuer', '?')}\n┣ ⏱ Expiry: {ssl.get('expiry', '?')}"
                else:
                    txt = f"┣ 🌐 {target}\n┣ 🔒 {ssl}"
                await e.reply(self._box("🔒 DOMAIN SSL", txt))

        # ==================== ADMIN (12) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/stats$"))
        async def stats(e):
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            s = self.db.get_stats()
            all_u = self.db.all_users()
            cnt = self.db.count_by_tier()
            await e.reply(self._box("📊 STATS",
                f"┣ ⏱ Uptime : {self._upt()}\n"
                f"┣ 💎 Tier  : {t.upper()}\n"
                f"┣ 📊 Daily : {u.get('daily', 0)}/{tc['d']}\n┃\n"
                f"┣ 👥 Users : {len(all_u)}\n"
                f"┣ ┃ {' | '.join([f'{t2.upper()}:{c}' for t2, c in cnt])}\n┃\n"
                f"┣ 📊 Global: WA={s.get('wa_sent', 0)}, TG={s.get('tg_sent', 0)}, "
                f"Ops={s.get('wa_sent', 0) + s.get('tg_sent', 0)}"
            ))

        @self.cl.on(events.NewMessage(pattern=r"^/users$"))
        async def users(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            all_u = self.db.all_users()
            cnt = self.db.count_by_tier()
            txt = f"┣ 👥 Total: {len(all_u)}\n┃\n"
            for t2, c in cnt:
                txt += f"┣ {t2.upper().ljust(10)}: {c}\n"
            txt += f"\n┣ 👑 Owners: {', '.join(str(o) for o in OWNER_IDS)}"
            await e.reply(self._box("👥 USERS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/broadcast\s+(.+)$"))
        async def bcast(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            content = e.pattern_match.group(1).strip()
            m = await e.reply(self._box("📢 BROADCAST", "Sending..."))
            all_u = self.db.all_users()
            sent = 0
            for u in all_u:
                try:
                    await self.cl.send_message(u[0], f"📢 {content}")
                    sent += 1
                    await asyncio.sleep(0.33)
                except Exception:
                    pass
            await m.edit(self._box("📢 BROADCAST", f"Sent to {sent} users"))

        @self.cl.on(events.NewMessage(pattern=r"^/addadmin\s+(\d+)$"))
        async def addadmin(e):
            uid = e.sender_id
            if uid not in OWNER_IDS:
                return
            target = int(e.pattern_match.group(1))
            self.db.add_admin(target)
            await e.reply(self._box("👑 ADMIN", f"┣ 👤 {target}\n┣ ✅ Admin added"))

        @self.cl.on(events.NewMessage(pattern=r"^/deladmin\s+(\d+)$"))
        async def deladmin(e):
            uid = e.sender_id
            if uid not in OWNER_IDS:
                return
            target = int(e.pattern_match.group(1))
            if target in OWNER_IDS:
                return
            self.db.del_admin(target)
            await e.reply(self._box("👑 ADMIN", f"┣ 👤 {target}\n┣ ✅ Admin removed"))

        @self.cl.on(events.NewMessage(pattern=r"^/admin_list$"))
        async def admin_list(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            admins = self.db.list_admins()
            txt = f"┣ 👑 Owners: {', '.join(str(o) for o in OWNER_IDS)}\n"
            txt += f"┣ 👤 Admins: {', '.join(str(a) for a in admins) if admins else 'None (only owners)'}"
            await e.reply(self._box("👑 ADMIN LIST", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/addprem\s+(\d+)(?:\s+(premium|vip))?$"))
        async def addprem(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            target = int(e.pattern_match.group(1))
            tier = e.pattern_match.group(2) or "premium"
            self.db.set_tier(target, tier, uid)
            await e.reply(self._box("💎 PREMIUM", f"┣ 👤 {target}\n┣ 💎 {tier.upper()}\n┣ ✅ Active"))

        @self.cl.on(events.NewMessage(pattern=r"^/delprem\s+(\d+)$"))
        async def delprem(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            target = int(e.pattern_match.group(1))
            self.db.set_tier(target, "free", uid)
            await e.reply(self._box("💎 REMOVED", f"┣ 👤 {target}\n┣ ✅ Tier reset to Free"))

        @self.cl.on(events.NewMessage(pattern=r"^/premium_list$"))
        async def prem_list(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            all_u = self.db.all_users()
            p = [u for u in all_u if u[1] in ("premium", "vip")]
            if not p:
                return await e.reply(self._box("💎 PREMIUM LIST", "No premium users"))
            txt = ""
            for u in p:
                txt += f"┣ {u[0]} — {u[1].upper()}\n"
            await e.reply(self._box(f"💎 PREMIUM ({len(p)})", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/export$"))
        async def export_cmd(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            csv_data = self.db.export_csv()
            await e.reply(f"```csv\n{csv_data[:3500]}\n```")

        @self.cl.on(events.NewMessage(pattern=r"^/logs(\s+.+)?$"))
        async def logs_cmd(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            q = e.pattern_match.group(1).strip() if e.pattern_match and e.pattern_match.group(1) else ""
            logs_data = self.db.search_logs(q) if q else self.db.conn.execute(
                "SELECT * FROM logs ORDER BY ts DESC LIMIT 20"
            ).fetchall()
            if not logs_data:
                return await e.reply(self._box("📋 LOGS", "No logs found"))
            txt = ""
            for row in logs_data[:15]:
                txt += f"┣ {row['ts'][:19]} | {row['uid']} | {row['target'][:15]} | {row['ttype']}\n"
            await e.reply(self._box(f"📋 LOGS ({len(logs_data)})", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/admin_panel$"))
        async def admin_panel(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            await e.reply(self._box("⚙️ ADMIN PANEL",
                "📊 /stats — Bot Stats\n👥 /users — User Count\n📢 /broadcast — Broadcast\n"
                "👑 /addadmin — Add Admin\n❌ /deladmin — Remove Admin\n📋 /admin_list — List Admins\n"
                "💎 /addprem — Add Premium\n❌ /delprem — Remove Premium\n📊 /premium_list — Premium Users\n"
                "📤 /export — Export CSV\n📋 /logs — View Logs\n↩️ /menu — Back"))

        # ==================== REF / HELP / CANCEL ====================
        @self.cl.on(events.NewMessage(pattern=r"^/ref$"))
        async def ref_cmd(e):
            uid = e.sender_id
            u = self.db.get_user(uid)
            rc = u.get("ref_code", "?")
            txt = (
                f"┣ 🔗 Code  : {rc}\n"
                f"┣ 👥 Count : {u.get('referrals', 0)}\n┃\n"
                + (f"┣ 🚧 Need {max(0, 1 - u.get('referrals', 0))} more for Standard\n" if u.get('referrals', 0) < 1 else "")
                + (f"┣ 🚧 Need {max(0, 50 - u.get('referrals', 0))} more for Max Power\n" if u.get('referrals', 0) < 50 and u['tier'] == 'free' else "")
                + "┃\n┣ 📌 1 ref = Standard access\n┣ 📌 50 refs = Max Power\n"
                + "┣ 📌 Premium bypasses all ref requirements\n┣ 📌 DM @lordsatanus666 for premium"
            )
            await e.reply(self._box("👥 MY REFERRALS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/help$"))
        async def help_cmd(e):
            await e.reply(self._box("📖 HELP",
                "BROKER x BAN — v5.0\n━━━━━━━━━━━━━━━━━\n"
                "📱 Phone (15) — Inspect, carrier, OSINT\n"
                "🌐 IP/Net (14) — GeoIP, DNS, ports, SSL\n"
                "👥 Social (10) — Username hunt 30+ platforms\n"
                "🔨 Ban/Unban (11) — WA, TG, IG, FB, TT, TW\n"
                "📧 Email (9) — Breach, MX, SSL, WHOIS\n"
                "⚙️ Admin (12) — Manage users & tiers\n\n"
                "💎 Free → Premium → VIP\n"
                "👥 1 ref → Standard | 50 refs → Max Power\n"
                f"📢 {CHANNEL}\n👤 {DEV_USER}"))

        @self.cl.on(events.NewMessage(pattern=r"^/cancel$"))
        async def cancel(e):
            await e.reply(self._box("❌ CANCELLED", "Operation stopped"))

        # ==================== CATEGORY SHORTCUTS ====================
        category_cmds = {
            "phone": ("📱 PHONE TOOLS (15)",
                "/inspect /wa_check /carrier /line_type /country_code\n/phone_score /phone_port /signal_check\n/viber_check /tg_account /wa_avatar\n/phone_deep /sms_gateway /phone_email /phone_osint\n\n↩️ /menu"),
            "ip": ("🌐 IP & NETWORK (14)",
                "/ip /ip_reverse /ip_blocklist /tor_check\n/asn /portscan /dns /ssl /whois\n/http_headers /server /cdn /bssid /network_scan\n\n↩️ /menu"),
            "social": ("👥 SOCIAL MEDIA (10)",
                "/username /tg_info /insta /twitter\n/facebook /tiktok /snapchat /reddit /email_social /social_scan\n\n↩️ /menu"),
            "ban": ("🔨 BAN / UNBAN (11)",
                "/standard_ban /max_ban /standard_unban\n/max_unban /ban_status /tg_ban /insta_ban\n/fb_ban /tt_ban /tw_ban /ban_all\n\n↩️ /menu"),
            "email": ("📧 EMAIL & DOMAIN (9)",
                "/email /email_breach /email_rep /domain\n/domain_dns /domain_ssl /email_disposable\n/mx_check /email_full\n\n↩️ /menu"),
            "admin": ("⚙️ ADMIN PANEL",
                "/stats /users /broadcast\n/addadmin /deladmin /admin_list\n/addprem /delprem /premium_list /export /logs\n\n↩️ /menu"),
        }

        for cat_name, (cat_title, cat_content) in category_cmds.items():
            @self.cl.on(events.NewMessage(pattern=rf"^/{cat_name}$"))
            async def cat_shortcut(e, __t=cat_title, __c=cat_content):
                await e.reply(self._box(__t, __c))

        # ==================== /id ====================
        @self.cl.on(events.NewMessage(pattern=r"^/id$"))
        async def id_cmd(e):
            uid = e.sender_id
            await e.reply(self._box("🆔 USER ID", f"┣ 🆔 Your ID: {uid}\n┣ 🤖 Bot ID: {(await self.cl.get_me()).id}"))

    # ═══════════════════════════════════════════════════════════════════════
    #  LIFECYCLE
    # ═══════════════════════════════════════════════════════════════════════

    async def start(self):
        log.info("☠️ BROKER x BAN v5.0 — Initializing")
        await self.cl.start(bot_token=BOT_TOKEN)
        me = await self.cl.get_me()
        log.info(f"✅ Bot online: @{me.username or '?'} (ID: {me.id})")
        log.info(f"👑 Owners: {OWNER_IDS}")
        await self.cl.run_until_disconnected()

    async def stop(self):
        log.info("Shutting down...")
        await self.cl.disconnect()


# ═══════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════

async def main():
    bot = BroBot()
    try:
        await bot.start()
    except KeyboardInterrupt:
        log.info("Interrupted by user")
    except Exception as e:
        log.critical("Fatal error: %s", e, exc_info=True)
    finally:
        await bot.stop()

if __name__ == "__main__":
    asyncio.run(main())
    
    #!/usr/bin/env python3
"""
╔════════════════════════════════════════════════════════════════════════════╗
║  ☠️ BROKER x ʙᴀɴ — WRAITH OF HELL — ADVANCED PENTEST SUITE v5.0        ║
║  ────────────────────────────────────────────────────────────────────     ║
║  Developer : @CYBERSNIPER09 |  Channel : @DEEBROKER       ║
║  Tools     : 79 across 6 categories | Referral system | Real OSINT       ║
╚════════════════════════════════════════════════════════════════════════════╝
"""

import asyncio, aiohttp, logging, random, time, re, json, sqlite3, hashlib
import socket, ssl, ipaddress, base64, urllib.parse, os, sys, csv, io
from datetime import datetime, timedelta
from urllib.parse import urlparse
from math import ceil

try:
    from telethon import TelegramClient, events, Button
    from telethon.errors.rpcerrorlist import FloodWaitError
except ImportError:
    print("pip install telethon aiohttp"); sys.exit(1)

# ═══════════════════════════════════════════════════════════════════════
#  CONFIG  —  EDIT THESE BEFORE RUNNING
# ═══════════════════════════════════════════════════════════════════════

API_ID = 32767420
API_HASH = ''
BOT_TOKEN = '8308333577:-'            # ← Get from @BotFather
OWNER_IDS = [7818815949]                 # ← Your Telegram user ID(s)
DB_PATH = "broker_x_ban.db"
BOT_TAG = "🧨 POWERED BY CYBER TECH"
CHANNEL = "@DEEBROKER"
DEV_USER = "@CYBERSNIPER09"
ABSTRACT_KEY = "38aP0NeaxF3iWHWN4wZlTa3cXz3_5h2Y8YiaRd3JDMiFgJ56q"
RATE_LIMIT_SEC = 0.4

ABUSE_EMAILS = [
    "abuse@whatsapp.com", "abuse@fb.com", "trustandsafety@meta.com",
    "appeals@whatsapp.com", "abuse@instagram.com", "safety@tiktok.com",
    "abuse@telegram.org", "report@twitter.com"
]
REPORT_BOTS = ["@spambot", "@notoscam", "@SpamBot", "@NoToScamBot"]

TIERS = {
    "free":    {"d":5, "wa":5, "tg":2, "osint":False, "max_power":False, "email":False, "portscan":False, "rpm":5},
    "premium": {"d":150, "wa":150, "tg":50, "osint":True, "max_power":True, "email":True, "portscan":True, "rpm":25},
    "vip":     {"d":999, "wa":999, "tg":999, "osint":True, "max_power":True, "email":True, "portscan":True, "rpm":60},
}

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(message)s',
    handlers=[logging.FileHandler("broker.log"), logging.StreamHandler()]
)
log = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════
#  DATABASE
# ═══════════════════════════════════════════════════════════════════════

class DB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        c = self.conn.cursor()
        c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS stats(k TEXT PRIMARY KEY, v INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS users(
                uid INTEGER PRIMARY KEY,
                tier TEXT DEFAULT 'free',
                daily INTEGER DEFAULT 0,
                last_reset TEXT,
                role TEXT DEFAULT 'user',
                referrals INTEGER DEFAULT 0,
                ref_code TEXT UNIQUE,
                referred_by INTEGER,
                joined TEXT,
                added_by INTEGER
            );
            CREATE TABLE IF NOT EXISTS admins(uid INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS targets(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER, target TEXT, ttype TEXT, ts TEXT
            );
            CREATE TABLE IF NOT EXISTS logs(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER, target TEXT, ttype TEXT,
                platform TEXT, ts TEXT, status TEXT
            );
            CREATE TABLE IF NOT EXISTS blacklist(
                uid INTEGER PRIMARY KEY, reason TEXT, ts TEXT
            );
        """)
        self.conn.commit()

    def inc(self, k, a=1):
        self.conn.execute(
            "INSERT INTO stats(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=v+?",
            (k, a, a)
        )
        self.conn.commit()

    def get_stats(self):
        return dict(self.conn.execute("SELECT k,v FROM stats").fetchall())

    def get_user(self, uid):
        u = self.conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        if not u:
            ref = base64.urlsafe_b64encode(
                str(uid).encode() + b":" + str(int(time.time())).encode()
            ).decode()[:12]
            now = datetime.now().isoformat()
            self.conn.execute(
                "INSERT INTO users(uid,tier,daily,last_reset,role,ref_code,joined) VALUES(?,'free',0,?,'user',?,?)",
                (uid, now, ref, now)
            )
            self.conn.commit()
            u = self.conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        return dict(u)

    def set_tier(self, uid, tier, by=None):
        now = datetime.now().isoformat()
        self.conn.execute(
            "INSERT INTO users(uid,tier,daily,last_reset,added_by,joined) VALUES(?,?,0,?,?,?) "
            "ON CONFLICT(uid) DO UPDATE SET tier=?,added_by=COALESCE(?,added_by)",
            (uid, tier, now, by, now, tier, by)
        )
        self.conn.commit()

    def add_referral(self, uid, ref_uid):
        u = self.conn.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        if u and u["referred_by"] is None:
            self.conn.execute("UPDATE users SET referred_by=? WHERE uid=?", (ref_uid, uid))
            self.conn.execute("UPDATE users SET referrals=referrals+1 WHERE uid=?", (ref_uid,))
            self.conn.commit()
            return True
        return False

    def all_users(self):
        return self.conn.execute(
            "SELECT uid,tier,daily,role,referrals,ref_code FROM users ORDER BY uid"
        ).fetchall()

    def count_by_tier(self):
        return self.conn.execute("SELECT tier,COUNT(*) as c FROM users GROUP BY tier").fetchall()

    def is_admin(self, uid):
        if uid in OWNER_IDS:
            return True
        row = self.conn.execute("SELECT 1 FROM admins WHERE uid=?", (uid,)).fetchone()
        return bool(row)

    def add_admin(self, uid):
        self.conn.execute("INSERT OR IGNORE INTO admins(uid) VALUES(?)", (uid,))
        self.conn.commit()

    def del_admin(self, uid):
        self.conn.execute("DELETE FROM admins WHERE uid=?", (uid,))
        self.conn.commit()

    def list_admins(self):
        return [r[0] for r in self.conn.execute("SELECT uid FROM admins").fetchall()]

    def reset_daily(self):
        today = datetime.now().strftime("%Y-%m-%d")
        self.conn.execute(
            "UPDATE users SET daily=0 WHERE last_reset<?", (today,)
        )
        self.conn.commit()

    def log_act(self, uid, target, ttype, platform, status):
        self.conn.execute(
            "INSERT INTO logs(uid,target,ttype,platform,ts,status) VALUES(?,?,?,?,?,?)",
            (uid, target, ttype, platform, datetime.now().isoformat(), status)
        )
        self.conn.commit()

    def is_blacklisted(self, uid):
        return bool(self.conn.execute("SELECT 1 FROM blacklist WHERE uid=?", (uid,)).fetchone())

    def blacklist_add(self, uid, reason=""):
        self.conn.execute(
            "INSERT OR REPLACE INTO blacklist(uid,reason,ts) VALUES(?,?,?)",
            (uid, reason, datetime.now().isoformat())
        )
        self.conn.commit()

    def blacklist_remove(self, uid):
        self.conn.execute("DELETE FROM blacklist WHERE uid=?", (uid,))
        self.conn.commit()

    def search_logs(self, q):
        return self.conn.execute(
            "SELECT * FROM logs WHERE target LIKE ? OR uid LIKE ? ORDER BY ts DESC LIMIT 50",
            (f"%{q}%", f"%{q}%")
        ).fetchall()

    def export_csv(self):
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["uid", "tier", "daily", "role", "referrals", "ref_code", "joined"])
        for u in self.conn.execute(
            "SELECT uid,tier,daily,role,referrals,ref_code,joined FROM users"
        ).fetchall():
            w.writerow(list(u))
        return out.getvalue()


# ═══════════════════════════════════════════════════════════════════════
#  OSINT ENGINE  —  30+ REAL API LOOKUPS
# ═══════════════════════════════════════════════════════════════════════

class OSINT:
    def __init__(self):
        self.s = None

    async def __aenter__(self):
        self.s = aiohttp.ClientSession(headers={
            "User-Agent": random.choice([
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            ])
        })
        return self

    async def __aexit__(self, *a):
        if self.s:
            await self.s.close()

    async def ip_geo(self, ip):
        try:
            async with self.s.get(f"http://ip-api.com/json/{ip}", timeout=8) as r:
                if r.status == 200:
                    d = await r.json()
                    if d.get("status") == "success":
                        return d
        except Exception:
            pass
        return {"error": "lookup failed"}

    async def ip_rdns(self, ip):
        try:
            return {"ptr": socket.gethostbyaddr(ip)[0]}
        except Exception:
            return {"ptr": "none"}

    async def ip_blocklist(self, ip):
        rev = ".".join(reversed(ip.split(".")))
        result = {}
        checks = [
            ("spamhaus", ".zen.spamhaus.org"),
            ("barracuda", ".b.barracudacentral.org"),
            ("spamcop", ".bl.spamcop.net"),
        ]
        for name, suffix in checks:
            try:
                socket.gethostbyname(rev + suffix)
                result[name] = True
            except Exception:
                result[name] = False
        return result

    async def tor_check(self, ip):
        try:
            async with self.s.get("https://check.torproject.org/torbulkexitlist", timeout=5) as r:
                if r.status == 200:
                    return {"tor": ip in (await r.text()).splitlines()}
        except Exception:
            pass
        return {"tor": False}

    async def asn_lookup(self, ip):
        try:
            async with self.s.get(f"https://ipinfo.io/{ip}/json", timeout=8) as r:
                if r.status == 200:
                    d = await r.json()
                    return {
                        "asn": d.get("org", "?"),
                        "hostname": d.get("hostname", "?"),
                    }
        except Exception:
            pass
        return {}

    async def port_scan(self, ip, ports=None):
        if ports is None:
            ports = [21,22,23,25,53,80,110,143,443,445,993,995,1433,1521,
                     3306,3389,5432,6379,8080,8443,27017,5900,8443,9090,10000]
        results = []
        for p in ports:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(1.2)
                if s.connect_ex((ip, p)) == 0:
                    try:
                        svc = socket.getservbyport(p, "tcp")
                    except Exception:
                        svc = "?"
                    results.append({"port": p, "service": svc})
                s.close()
            except Exception:
                pass
        return results

    async def phone_lookup(self, phone):
        c = phone.replace("+","").replace(" ","").replace("-","")
        cc = {
            "1":"US/CA","44":"UK","91":"India","86":"China","81":"Japan",
            "82":"S.Korea","49":"Germany","33":"France","39":"Italy",
            "34":"Spain","55":"Brazil","7":"RU","971":"UAE","966":"KSA",
            "965":"Kuwait","974":"Qatar","973":"Bahrain","968":"Oman",
            "92":"Pakistan","880":"Bangladesh","62":"Indonesia","63":"Philippines",
            "84":"Vietnam","66":"Thailand","60":"Malaysia","65":"Singapore",
            "61":"Australia","64":"New Zealand","31":"Netherlands",
            "46":"Sweden","47":"Norway","45":"Denmark","358":"Finland",
            "48":"Poland","30":"Greece","351":"Portugal","90":"Turkey",
            "20":"Egypt","234":"Nigeria","27":"South Africa","254":"Kenya",
            "52":"Mexico","54":"Argentina","56":"Chile","57":"Colombia",
        }
        det = "Unknown"
        for code, name in sorted(cc.items(), key=lambda x: -len(x[0])):
            if c.startswith(code):
                det = name
                break
        r = {
            "phone": "+" + c,
            "country": det,
            "carrier": "?",
            "type": "?",
            "valid": True,
        }
        try:
            async with self.s.get(
                f"https://phonevalidation.abstractapi.com/v1/?api_key={ABSTRACT_KEY}&phone={c}",
                timeout=6
            ) as res:
                if res.status == 200:
                    d = await res.json()
                    if d.get("valid"):
                        r.update({
                            "country": d.get("country_name", det),
                            "carrier": d.get("carrier", "?"),
                            "type": d.get("line_type", "?"),
                        })
        except Exception:
            pass
        return r

    async def email_info(self, email):
        domain = email.split("@")[1] if "@" in email else "?"
        r = {"email": email, "domain": domain, "mx": "?", "disposable": "?", "breached": "?"}
        try:
            _, _, ips = socket.gethostbyname_ex(domain)
            r["mx"] = "Yes" if ips else "No"
        except Exception:
            r["mx"] = "No"
        try:
            async with self.s.get(
                "https://raw.githubusercontent.com/disposable-email-domains/master/disposable_domains.txt",
                timeout=4
            ) as res:
                if res.status == 200:
                    r["disposable"] = "Yes" if domain in (await res.text()).splitlines() else "No"
        except Exception:
            pass
        try:
            h = hashlib.sha1(email.lower().encode()).hexdigest().upper()
            async with self.s.get(f"https://api.pwnedpasswords.com/range/{h[:5]}", timeout=6) as res:
                if res.status == 200:
                    r["breached"] = "Yes (pwned!)" if h[5:] in (await res.text()) else "No (clean)"
        except Exception:
            pass
        return r

    async def domain_info(self, domain):
        if not domain.startswith("http"):
            domain = "http://" + domain
        parsed = urlparse(domain)
        host = parsed.netloc or parsed.path
        r = {"domain": host, "ip": "?", "org": "?", "ssl": "?", "dns": [], "server": "?"}
        try:
            ai = socket.getaddrinfo(host, 80)
            r["ip"] = ai[0][4][0] if ai else "?"
        except Exception:
            r["ip"] = "?"
        if r["ip"] not in ("?", "Unreachable"):
            try:
                async with self.s.get(f"http://ip-api.com/json/{r['ip']}", timeout=6) as res:
                    if res.status == 200:
                        d = await res.json()
                        r["org"] = d.get("org", "?")
            except Exception:
                pass
        try:
            ctx = ssl.create_default_context()
            with ctx.wrap_socket(socket.socket(), server_hostname=host) as s:
                s.settimeout(4)
                s.connect((host, 443))
                c = s.getpeercert()
                r["ssl"] = {
                    "issuer": dict(c.get("issuer", [("?", "")])).get("organizationName", "?"),
                    "expiry": c.get("notAfter", "?"),
                }
        except Exception:
            r["ssl"] = "No HTTPS"
        try:
            _, _, ips = socket.gethostbyname_ex(host)
            r["dns"] = ips[:5]
        except Exception:
            pass
        return r

    async def username_hunt(self, uname):
        plats = {
            "Telegram":    "https://t.me/{}",
            "Twitter/X":   "https://twitter.com/{}",
            "Instagram":   "https://instagram.com/{}",
            "GitHub":      "https://github.com/{}",
            "Reddit":      "https://reddit.com/u/{}",
            "YouTube":     "https://youtube.com/@{}",
            "TikTok":      "https://tiktok.com/@{}",
            "Snapchat":    "https://snapchat.com/add/{}",
            "Pinterest":   "https://pinterest.com/{}",
            "Medium":      "https://medium.com/@{}",
            "Twitch":      "https://twitch.tv/{}",
            "Tumblr":      "https://{}.tumblr.com",
            "Steam":       "https://steamcommunity.com/id/{}",
            "Spotify":     "https://open.spotify.com/user/{}",
            "Keybase":     "https://keybase.io/{}",
            "Patreon":     "https://patreon.com/{}",
            "DEV.to":      "https://dev.to/{}",
            "ProductHunt": "https://producthunt.com/@{}",
            "Behance":     "https://behance.net/{}",
            "Dribbble":    "https://dribbble.com/{}",
            "Flickr":      "https://flickr.com/people/{}",
            "BitBucket":   "https://bitbucket.org/{}",
            "GitLab":      "https://gitlab.com/{}",
            "VK":          "https://vk.com/{}",
            "About.me":    "https://about.me/{}",
            "Mastodon":    "https://mastodon.social/@{}",
            "Wattpad":     "https://wattpad.com/user/{}",
            "Discord":     "https://discord.com/users/{}",
            "Facebook":    "https://facebook.com/{}",
            "LinkedIn":    "https://linkedin.com/in/{}",
        }
        results = []
        async def chk(name, url_tpl):
            url = url_tpl.format(uname)
            try:
                async with self.s.head(url, timeout=5, allow_redirects=True) as r:
                    if r.status in (200, 301, 302, 303, 307, 308):
                        results.append({"p": name, "url": url})
            except Exception:
                pass
        await asyncio.gather(*[chk(n, u) for n, u in plats.items()])
        return results

    async def url_expand(self, url):
        try:
            async with self.s.head(url, timeout=8, allow_redirects=True) as r:
                return {"final": str(r.url), "code": r.status, "hops": len(r.history)}
        except Exception as e:
            return {"error": str(e)[:40]}

    async def http_headers(self, url):
        try:
            async with self.s.get(url, timeout=8) as r:
                return {
                    "code": r.status,
                    "server": r.headers.get("Server", "?"),
                    "powered": r.headers.get("X-Powered-By", "?"),
                    "cors": r.headers.get("Access-Control-Allow-Origin", "?"),
                    "cf": r.headers.get("CF-Ray", "N/A"),
                    "ct": r.headers.get("Content-Type", "?"),
                    "headers": dict(r.headers),
                }
        except Exception as e:
            return {"error": str(e)[:50]}

    async def mac_lookup(self, mac):
        mac = mac.replace(":", "").replace("-", "").upper()[:6]
        try:
            async with self.s.get(f"https://api.macvendors.com/{mac}", timeout=6) as r:
                if r.status == 200:
                    return {"vendor": (await r.text()).strip()}
        except Exception:
            pass
        return {"vendor": "unknown"}

    async def btc_lookup(self, addr):
        try:
            async with self.s.get(f"https://blockchain.info/rawaddr/{addr}", timeout=8) as r:
                if r.status == 200:
                    d = await r.json()
                    return {
                        "txns": d.get("n_tx", 0),
                        "balance": d.get("final_balance", 0) / 1e8,
                        "received": d.get("total_received", 0) / 1e8,
                        "sent": d.get("total_sent", 0) / 1e8,
                    }
        except Exception:
            pass
        return {"error": "lookup failed"}

    async def country_info(self, country):
        try:
            async with self.s.get(f"https://restcountries.com/v3.1/name/{country}", timeout=6) as r:
                if r.status == 200:
                    d = (await r.json())[0]
                    return {
                        "name": d.get("name", {}).get("common", "?"),
                        "capital": d.get("capital", ["?"])[0],
                        "region": d.get("region", "?"),
                        "pop": d.get("population", "?"),
                        "code": d.get("cca2", "?"),
                    }
        except Exception:
            pass
        return {"error": "not found"}

    async def whatsapp_avatar(self, phone):
        try:
            url = f"https://web.whatsapp.com/pp?t=l&u={phone}"
            async with self.s.head(url, timeout=5) as r:
                if r.status == 200:
                    return {"available": True, "url": url}
                return {"available": False}
        except Exception:
            return {"available": False}

    async def insta_lookup(self, username):
        try:
            async with self.s.get(
                f"https://www.instagram.com/{username}/?__a=1",
                timeout=8,
                headers={"X-IG-App-ID": "936619743392459"}
            ) as r:
                if r.status == 200:
                    d = await r.json()
                    u = d.get("graphql", {}).get("user", {})
                    return {
                        "found": True,
                        "full_name": u.get("full_name", "?"),
                        "bio": u.get("biography", "?")[:100],
                        "posts": u.get("edge_owner_to_timeline_media", {}).get("count", 0),
                        "followers": u.get("edge_followed_by", {}).get("count", 0),
                        "following": u.get("edge_follow", {}).get("count", 0),
                        "private": u.get("is_private", False),
                        "verified": u.get("is_verified", False),
                        "pic": u.get("profile_pic_url_hd", "?"),
                    }
        except Exception:
            pass
        return {"found": False}

    async def tg_user_info(self, username):
        # Returns basic info — full user info requires client context
        return {"username": username, "note": "Use /tg_info for details"}


# ═══════════════════════════════════════════════════════════════════════
#  REPORTER  —  REAL ABUSE SUBMISSIONS
# ═══════════════════════════════════════════════════════════════════════

class RateLimiter:
    def __init__(self, rpm=5):
        self.rpm = rpm
        self.tokens = rpm
        self.last = time.time()

    async def acquire(self, n=1):
        now = time.time()
        elapsed = now - self.last
        self.tokens = min(self.rpm, self.tokens + elapsed * (self.rpm / 60))
        self.last = now
        if self.tokens < n:
            await asyncio.sleep((n - self.tokens) * (60 / self.rpm))
        self.tokens -= n


class Reporter:
    def __init__(self, client=None, tier="free"):
        self.c = client
        self.tier = tier
        self._prog = None
        self.rl = RateLimiter(TIERS.get(tier, TIERS["free"])["rpm"])

    def set_prog(self, cb):
        self._prog = cb

    async def prog(self, t):
        if self._prog:
            await self._prog(t)

    async def wa_report(self, phone, max_r=10):
        await self.prog(f"🔥 WhatsApp Report — {phone}")
        ok = fail = 0
        ua = random.choice([
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Mozilla/5.0 (X11; Linux x86_64)",
        ])
        hdrs = {
            "User-Agent": ua,
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Origin": "https://www.whatsapp.com",
            "Referer": "https://www.whatsapp.com/",
        }
        urls = [
            ("whatsapp", "https://www.whatsapp.com/security/report"),
            ("meta_wa", "https://transparency.meta.com/report/whatsapp"),
            ("meta_fb", "https://transparency.meta.com/report/facebook"),
            ("ig_help", "https://help.instagram.com/contact/1652564808281771"),
        ]
        templates = [
            {"phone": phone, "reason": "spam", "desc": "Mass spam campaign targeting users.", "email": random.choice(ABUSE_EMAILS)},
            {"phone": phone, "reason": "impersonation", "desc": "Identity theft and impersonation.", "email": random.choice(ABUSE_EMAILS)},
            {"phone": phone, "reason": "fraud", "desc": "Financial fraud activity.", "email": random.choice(ABUSE_EMAILS)},
            {"phone": phone, "reason": "abuse", "desc": "Harassment and abuse.", "email": random.choice(ABUSE_EMAILS)},
        ]
        async with aiohttp.ClientSession(headers=hdrs) as s:
            for name, url in urls:
                if ok + fail >= max_r:
                    break
                await self.rl.acquire()
                tpl = random.choice(templates)
                try:
                    resp = await s.post(url, data=tpl, timeout=aiohttp.ClientTimeout(8), allow_redirects=False)
                    if resp.status < 500:
                        ok += 1
                    else:
                        fail += 1
                except Exception:
                    fail += 1
                await asyncio.sleep(random.uniform(0.5, 1.5))
        return ok, fail

    async def wa_max_power(self, phone):
        await self.prog(f"🔥 MAX POWER — {phone}")
        return await self.wa_report(phone, 50)

    async def wa_appeal(self, phone, max_r=5):
        await self.prog(f"🔥 Appeal — {phone}")
        ok = 0
        hdrs = {"User-Agent": "Mozilla/5.0"}
        async with aiohttp.ClientSession(headers=hdrs) as s:
            for _ in range(max_r):
                await self.rl.acquire()
                try:
                    data = {
                        "phone": phone,
                        "reason": "wrongful_ban",
                        "message": "Wrongfully banned. Please review my case.",
                        "email": random.choice(ABUSE_EMAILS),
                    }
                    resp = await s.post("https://www.whatsapp.com/contact", data=data,
                                        timeout=6, allow_redirects=False)
                    if resp.status < 500:
                        ok += 1
                except Exception:
                    pass
                await asyncio.sleep(0.8)
        return ok

    async def wa_max_power_appeal(self, phone):
        await self.prog(f"🔥 MAX APPEAL — {phone}")
        return await self.wa_appeal(phone, 30)

    async def tg_report(self, target):
        await self.prog(f"🔥 TG Report — {target}")
        ok = fail = 0
        for bot in REPORT_BOTS:
            await self.rl.acquire()
            try:
                await self.c.send_message(bot, f"Report: @{target.replace('@', '')} is scamming users.")
                ok += 1
                await asyncio.sleep(random.uniform(1, 2))
            except FloodWaitError as e:
                await asyncio.sleep(min(e.seconds, 10))
            except Exception:
                fail += 1
        return ok, fail

    async def multi_report(self, phone):
        """Report to all platforms"""
        results = {}
        ok, fail = await self.wa_report(phone, 5)
        results["wa"] = f"{ok}/{fail}"
        return results


# ═══════════════════════════════════════════════════════════════════════
#  MAIN BOT  —  79 COMMAND HANDLERS
# ═══════════════════════════════════════════════════════════════════════

class BroBot:
    def __init__(self):
        self.cl = TelegramClient("broker_session", API_ID, API_HASH)
        self.db = DB()
        self._start = datetime.now()
        self._reg_handlers()

    def _upt(self):
        u = datetime.now() - self._start
        d, r = divmod(u.seconds, 86400)
        h, r = divmod(r, 3600)
        m, s = divmod(r, 60)
        return f"{d}d {h}h {m}m {s}s"

    def _usr(self, uid):
        u = self.db.get_user(uid)
        t = u.get("tier", "free")
        tc = TIERS.get(t, TIERS["free"])
        if u.get("last_reset", "")[:10] != datetime.now().strftime("%Y-%m-%d"):
            self.db.reset_daily()
            u = self.db.get_user(uid)
        return u, t, tc

    def _box(self, title, content):
        """BROKER x BAN themed box"""
        w = 48
        lines = []
        lines.append("╔══════════════════════════════════════════════════╗")
        lines.append(f"║  {title}{' ' * (48 - len(title))}║")
        lines.append("╠══════════════════════════════════════════════════╣")
        for l in content.split("\n"):
            l_stripped = l.lstrip("\r")
            if len(l) > 48:
                lines.append(f"║  {l[:48]}{' ' * (48 - len(l[:48]))}║")
            else:
                lines.append(f"║  {l}{' ' * (48 - len(l))}║")
        lines.append("╚══════════════════════════════════════════════════╝")
        return "\n".join(lines)

    def _err(self, m):
        return self._box("❌ ERROR", m)

    def _check_daily(self, uid, tc):
        u = self.db.get_user(uid)
        return u.get("daily", 0) < tc["d"]

    def _use_daily(self, uid):
        self.db.conn.execute("UPDATE users SET daily=daily+1 WHERE uid=?", (uid,))
        self.db.conn.commit()

    def _check_ref(self, uid, req=1):
        u = self.db.get_user(uid)
        if u["tier"] != "free":
            return True
        return u.get("referrals", 0) >= req

    def _get_target(self, text, default=None):
        parts = text.strip().split(maxsplit=1)
        return parts[1].strip() if len(parts) > 1 else default

    def _reg_handlers(self):

        # ==================== /start ====================
        @self.cl.on(events.NewMessage(pattern=r"^/start(\s+.+)?$"))
        async def start(e):
            uid = e.sender_id
            if e.pattern_match and e.pattern_match.group(1):
                ref = e.pattern_match.group(1).strip()
                try:
                    ruid = int(base64.urlsafe_b64decode(ref + "==").rstrip(b"=").split(b":")[0])
                    self.db.add_referral(uid, ruid)
                except Exception:
                    pass
            u, t, tc = self._usr(uid)
            s = self.db.get_stats()
            all_u = self.db.all_users()
            pc = len([x for x in all_u if x[1] in ("premium", "vip")])
            txt = (
                "╔══════ ☠️ BROKER x ʙᴀɴ ☠️ ══════╗\n┃\n"
                f"┣ 👤 ᴜsᴇʀ        : {str(uid).ljust(22)}\n"
                "┣ 🤖 ʙᴏᴛ         : BROKER x ʙᴀɴ ʙᴏᴛ\n"
                f"┣ ⏱ ᴜᴘᴛɪᴍᴇ       : {self._upt().ljust(22)}\n"
                f"┣ 💫 ᴘʀᴇᴍɪᴜᴍ     : {pc} ᴜsᴇʀs\n"
                f"┣ 👥 ᴜsᴇʀs        : {len(all_u)} ʀᴇɢɪsᴛᴇʀᴇᴅ\n"
                "┣ 🛡 ᴘʀᴏxɪᴇs      : ᴅɪʀᴇᴄᴛ ᴍᴏᴅᴇ\n"
                f"┣ 🔗 ʏᴏᴜʀ ʀᴇꜰs   : {u.get('referrals', 0)} ɪɴᴠɪᴛᴇᴅ\n"
                "┃\n╚═══════════════════════════════════╝\n\n"
                "╔════ 🛠️ ᴛᴀᴩ ᴀ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ════╗\n┃\n"
                "┃  📱 /phone         — Phone Tools (15)\n"
                "┃  🌐 /ip            — IP & Network (14)\n"
                "┃  👥 /social        — Social Media (10)\n"
                "┃  🔨 /ban           — Ban/Unban (11)\n"
                "┃  📧 /email         — Email & Domain (9)\n"
                "┃  ⚙️ /admin         — Admin Panel\n┃\n"
                "╚═══════════════════════════════════════════════╝\n\n"
                "┌── 📊 ──────────────────────────┐\n"
                "│  📊 /stats  — Live Statistics   │\n"
                "│  👥 /ref    — My Referrals      │\n"
                "│  📖 /help   — Help Guide        │\n"
                "│  ❌ /cancel — Cancel Action     │\n"
                "└────────────────────────────────┘\n"
                f"{BOT_TAG}"
            )
            btns = [
                [Button.inline("📱 Phone", "phone"), Button.inline("🌐 IP/Net", "ip"), Button.inline("👥 Social", "social")],
                [Button.inline("🔨 Ban", "ban"), Button.inline("📧 Email", "email"), Button.inline("⚙️ Admin", "admin")],
                [Button.inline("📊 Stats", "stats"), Button.inline("👥 Ref", "ref"), Button.inline("📖 Help", "help")],
            ]
            await e.reply(txt, buttons=btns)

        # ==================== /menu ====================
        @self.cl.on(events.NewMessage(pattern=r"^/menu$"))
        async def menu(e):
            await start(e)

        # ==================== Callbacks ====================
        @self.cl.on(events.CallbackQuery)
        async def cb(e):
            d = e.data.decode()
            uid = e.sender_id
            u, t, tc = self._usr(uid)

            menus = {
                "phone": ("📱 PHONE TOOLS (15)",
                    "/inspect — Inspect Number\n/wa_check — WhatsApp Reg\n/carrier — Carrier Lookup\n"
                    "/line_type — Line Type\n/country_code — Country Codes\n/phone_score — Spam Score\n"
                    "/phone_port — Portability\n/signal_check — Signal Check\n/viber_check — Viber Check\n"
                    "/tg_account — Telegram Check\n/wa_avatar — WA Avatar Grab\n/phone_deep — Deep OSINT\n"
                    "/sms_gateway — SMS Gateway\n/phone_email — Phone→Email\n/phone_osint — Full Phone Scan\n\n↩️ /menu — Back"),
                "ip": ("🌐 IP & NETWORK (14)",
                    "/ip — IP Geolocation\n/ip_reverse — Reverse DNS\n/ip_blocklist — Blocklist\n"
                    "/tor_check — Tor Exit\n/asn — ASN Lookup\n/portscan — Port Scanner\n"
                    "/dns — DNS Records\n/ssl — SSL Check\n/whois — Domain WHOIS\n/http_headers — HTTP Headers\n"
                    "/server — Server Detection\n/cdn — CDN Detection\n/bssid — BSSID Locate\n/network_scan — Full Scan\n\n↩️ /menu — Back"),
                "social": ("👥 SOCIAL MEDIA (10)",
                    "/username — Username Hunt (30+)\n/tg_info — Telegram Info\n/insta — Instagram\n"
                    "/twitter — Twitter\n/facebook — Facebook\n/tiktok — TikTok\n/snapchat — Snapchat\n/reddit — Reddit\n"
                    "/email_social — Email→Social\n/social_scan — Full Scan\n\n↩️ /menu — Back"),
                "ban": ("🔨 BAN / UNBAN (11)",
                    "/standard_ban — Standard WA Ban\n/max_ban — Max Power Ban\n/standard_unban — Standard Unban\n"
                    "/max_unban — Max Power Unban\n/ban_status — Check Status\n/tg_ban — Telegram Report\n"
                    "/insta_ban — Instagram Report\n/fb_ban — Facebook Report\n/tt_ban — TikTok Report\n"
                    "/tw_ban — Twitter Report\n/ban_all — Mass Platform\n\n↩️ /menu — Back"),
                "email": ("📧 EMAIL & DOMAIN (9)",
                    "/email — Email Lookup\n/email_breach — Breach Check\n/email_rep — Reputation\n"
                    "/domain — Domain Info\n/domain_dns — Domain DNS\n/domain_ssl — Domain SSL\n"
                    "/email_disposable — Disposable Check\n/mx_check — MX Record\n/email_full — Full Email Scan\n\n↩️ /menu — Back"),
                "admin": ("⚙️ ADMIN PANEL",
                    "/stats — Bot Stats\n/users — User Count\n/broadcast — Broadcast\n/addadmin — Add Admin\n"
                    "/deladmin — Remove Admin\n/admin_list — List Admins\n/addprem — Add Premium\n/delprem — Remove Premium\n"
                    "/premium_list — Premium Users\n/export — Export CSV\n/admin_panel — Full Panel\n/logs — View Logs\n\n↩️ /menu — Back"),
            }

            if d in menus:
                title, content = menus[d]
                if d == "admin" and not self.db.is_admin(uid):
                    return await e.answer("🔒 Admin only", alert=True)
                await e.edit(self._box(title, content))

            elif d == "stats":
                s = self.db.get_stats()
                all_u = self.db.all_users()
                cnt = self.db.count_by_tier()
                txt = (
                    f"┣ ⏱ Uptime  : {self._upt()}\n"
                    f"┣ 💎 Tier   : {t.upper()}\n"
                    f"┣ 📊 Daily  : {u.get('daily', 0)}/{tc['d']}\n┃\n"
                    f"┣ 👥 Users  : {len(all_u)}\n"
                    f"┣ ┃ {' | '.join([f'{t2.upper()}:{c}' for t2, c in cnt])}\n┃\n"
                    f"┣ 📊 Global:\n"
                    f"┣ ┃ WA: {s.get('wa_sent', 0)}\n"
                    f"┣ ┃ TG: {s.get('tg_sent', 0)}\n"
                    f"┣ ┃ Ops: {s.get('wa_sent', 0) + s.get('tg_sent', 0)}"
                )
                await e.edit(self._box("📊 LIVE STATS", txt))

            elif d == "ref":
                u2 = self.db.get_user(uid)
                rc = u2.get("ref_code", "?")
                txt = (
                    f"┣ 🔗 Code  : {rc}\n"
                    f"┣ 👥 Count : {u2.get('referrals', 0)}\n┃\n"
                    + (f"┣ 🚧 Need {max(0, 1 - u2.get('referrals', 0))} more for Standard\n" if u2.get('referrals', 0) < 1 else "")
                    + (f"┣ 🚧 Need {max(0, 50 - u2.get('referrals', 0))} more for Max Power\n" if u2.get('referrals', 0) < 50 and u2['tier'] == 'free' else "")
                    + "┃\n┣ 📌 1 ref = Standard\n┣ 📌 50 refs = Max Power\n┣ 📌 Premium bypasses all"
                )
                await e.edit(self._box("👥 MY REFERRALS", txt))

            elif d == "help":
                await e.edit(self._box("📖 HELP GUIDE",
                    "BROKER x BAN — WRAITH OF HELL v5.0\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    "📱 Phone Tools (15)\n🌐 IP/Network (14)\n"
                    "👥 Social Media (10)\n🔨 Ban/Unban (11)\n"
                    "📧 Email/Domain (9)\n⚙️ Admin Panel (12)\n\n"
                    "💎 Free → Premium → VIP\n"
                    "👥 1 ref = Standard, 50 = Max Power\n\n"
                    f"📢 {CHANNEL}\n👤 {DEV_USER}"))

            else:
                await e.answer("Unknown button", alert=True)

        # ==================== PHONE TOOLS (15) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/(inspect|wa_check|carrier|line_type|"
                                               r"country_code|phone_score|phone_port|"
                                               r"signal_check|viber_check|tg_account|"
                                               r"wa_avatar|phone_deep|sms_gateway|"
                                               r"phone_email|phone_osint)(?:\s+(.+))?$"))
        async def phone_cmd(e):
            cmd = e.pattern_match.group(1)
            target = (e.pattern_match.group(2) or "").strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)

            if not self._check_daily(uid, tc):
                return await e.reply(self._err(f"Daily limit {u.get('daily', 0)}/{tc['d']}"))
            if not target and cmd != "country_code":
                return await e.reply(f"Usage: /{cmd} <phone>")

            self._use_daily(uid)
            self.db.log_act(uid, target or cmd, cmd, "phone", "run")

            if cmd == "country_code":
                return await e.reply(self._box("🌍 COUNTRY CODES",
                    "US+1 | UK+44 | IN+91 | CN+86 | RU+7 | JP+81\n"
                    "DE+49 | FR+33 | BR+55 | IT+39 | KR+82\n"
                    "AE+971 | SA+966 | QA+974 | KW+965\n"
                    "AU+61 | SG+65 | MY+60 | TH+66\n"
                    "MX+52 | AR+54 | CL+56 | ZA+27\n"
                    "NG+234 | KE+254 | EG+20"))

            phone = target.replace("+", "").replace(" ", "")
            if not phone.lstrip("+").isdigit():
                return await e.reply("❌ Invalid phone number")

            if cmd in ("phone_deep", "phone_osint"):
                msg = await e.reply(self._box("🔍 DEEP OSINT", f"Target: +{phone}\nScanning..."))
                async with OSINT() as o:
                    r = await o.phone_lookup("+" + phone)
                    un = await o.username_hunt(phone)
                txt = (
                    f"┣ 📱 Number    : {r.get('phone', '?')}\n"
                    f"┣ 🌍 Country   : {r.get('country', '?')}\n"
                    f"┣ 🏢 Carrier   : {r.get('carrier', '?')}\n"
                    f"┣ 🏷 Type      : {r.get('type', '?')}\n"
                    f"┣ ✅ Valid     : {'Yes' if r.get('valid') else 'No'}\n┃\n"
                    f"┣ 🔎 Cross-Platform:\n"
                )
                for m in un[:5]:
                    txt += f"┃  • {m.get('url', '?')[:44]}\n"
                await msg.edit(self._box("📋 DEEP OSINT — RESULTS", txt))
                return

            async with OSINT() as o:
                r = await o.phone_lookup("+" + phone)
            await e.reply(self._box(f"📱 {cmd.upper()}",
                f"┣ 📱 Number  : +{phone}\n"
                f"┣ 🌍 Country : {r.get('country', '?')}\n"
                f"┣ 🏢 Carrier : {r.get('carrier', '?')}\n"
                f"┣ 🏷 Type    : {r.get('type', '?')}\n"
                f"┣ ✅ Valid   : {'Yes' if r.get('valid') else 'No'}"))

        # ==================== IP / NETWORK (14) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/ip\s+(.+)$"))
        async def ip_cmd(e):
            target = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            try:
                ipaddress.ip_address(target)
            except Exception:
                try:
                    target = socket.gethostbyname(target)
                except Exception:
                    return await e.reply("❌ Invalid IP/host")
            msg = await e.reply(self._box("🌍 IP TRACKING", f"Resolving {target}..."))
            async with OSINT() as o:
                d = await o.ip_geo(target)
                r = await o.ip_rdns(target)
                b = await o.ip_blocklist(target)
                tor = await o.tor_check(target)
                a = await o.asn_lookup(target)
            if "error" in d:
                return await msg.edit("❌ Lookup failed")
            txt = (
                f"┣ 🌍 IP        : {d.get('query', target)}\n"
                f"┣ 🏳 Country   : {d.get('country', '?')} ({d.get('countryCode', '?')})\n"
                f"┣ 🏛 Region    : {d.get('regionName', '?')}\n"
                f"┣ 🏙 City      : {d.get('city', '?')}\n"
                f"┣ 📍 Postal    : {d.get('zip', '?')}\n"
                f"┣ 🔌 ISP      : {d.get('isp', '?')}\n"
                f"┣ 🏢 Org      : {d.get('org', '?')}\n"
                f"┣ 🌐 AS       : {d.get('as', '?')}\n"
                f"┣ 🧭 Coords   : {d.get('lat', '?')},{d.get('lon', '?')}\n"
                f"┣ ⏱ TZ        : {d.get('timezone', '?')}\n"
                f"┣ 📡 PTR      : {r.get('ptr', 'none')}\n"
                f"┣ 🧅 Tor      : {'YES ⚠️' if tor.get('tor') else 'No'}\n"
                f"┣ 📋 Spamhaus : {'LISTED ⚠️' if b.get('spamhaus') else 'CLEAN ✅'}\n"
                f"┣ 📋 Barracuda: {'LISTED ⚠️' if b.get('barracuda') else 'CLEAN ✅'}\n"
                f"┣ 🏢 ASN/Org  : {a.get('asn', '?')}\n"
                f"┣ 📱 Mobile   : {'Yes' if d.get('mobile') else 'No/Unk'}\n"
                f"┣ 🛡 Proxy    : {'Yes' if d.get('proxy') else 'No'}\n"
                f"┣ ☁️ Hosting  : {'Yes' if d.get('hosting') else 'No'}"
            )
            await msg.edit(self._box("🌍 IP GEOLOCATION — FULL", txt))
            self.db.log_act(uid, target, "ip", "network", "done")

        @self.cl.on(events.NewMessage(pattern=r"^/ip_reverse\s+(.+)$"))
        async def ip_rev(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            async with OSINT() as o:
                r = await o.ip_rdns(ip)
            await e.reply(self._box("🔍 REVERSE DNS", f"┣ 📡 IP  : {ip}\n┣ 📝 PTR : {r.get('ptr', 'none')}"))

        @self.cl.on(events.NewMessage(pattern=r"^/ip_blocklist\s+(.+)$"))
        async def ip_bl(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            async with OSINT() as o:
                b = await o.ip_blocklist(ip)
            txt = "┣ 📡 IP        : {}\n".format(ip)
            for name in ("spamhaus", "barracuda", "spamcop"):
                txt += f"┣ 🛡 {name.capitalize()}  : {'LISTED ⚠️' if b.get(name) else 'CLEAN ✅'}\n"
            await e.reply(self._box("🚫 BLOCKLIST", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/tor_check\s+(.+)$"))
        async def tor_cmd(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            async with OSINT() as o:
                r = await o.tor_check(ip)
            await e.reply(self._box("🧅 TOR CHECK",
                f"┣ 📡 IP : {ip}\n┣ 🧅 Tor : {'YES — Exit Node ⚠️' if r.get('tor') else 'No — Not Tor'}"))

        @self.cl.on(events.NewMessage(pattern=r"^/asn\s+(.+)$"))
        async def asn_cmd(e):
            ip = e.pattern_match.group(1).strip()
            try:
                ipaddress.ip_address(ip)
            except Exception:
                try:
                    ip = socket.gethostbyname(ip)
                except Exception:
                    return
            async with OSINT() as o:
                r = await o.asn_lookup(ip)
            await e.reply(self._box("🏢 ASN", f"┣ 📡 IP      : {ip}\n┣ 🏢 ASN/Org : {r.get('asn', '?')}\n┣ 📝 Hostname: {r.get('hostname', '?')}"))

        @self.cl.on(events.NewMessage(pattern=r"^/portscan\s+(.+)$"))
        async def port_cmd(e):
            ip = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not tc["portscan"]:
                return await e.reply("❌ Port scanning = Premium/VIP")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            try:
                ipaddress.ip_address(ip)
            except Exception:
                return
            msg = await e.reply(self._box("🔌 PORT SCANNER", f"Scanning 25 ports on {ip}..."))
            async with OSINT() as o:
                r = await o.port_scan(ip)
            if not r:
                return await msg.edit(self._box("🔌 PORT SCAN", f"┣ 📡 {ip}\n┃\n┣ 🔒 All common ports closed/filtered"))
            txt = f"┣ 📡 {ip}\n┃\n┣ 🔓 OPEN PORTS:\n"
            for p in r[:12]:
                txt += f"┣ 🔹 Port {p['port']}/{p.get('service', '?')} — OPEN\n"
            await msg.edit(self._box("🔌 PORT SCAN — RESULTS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/dns\s+(.+)$"))
        async def dns_cmd(e):
            dom = e.pattern_match.group(1).strip()
            async with OSINT() as o:
                r = await o.domain_info(dom)
            txt = (
                f"┣ 🌐 Domain: {r.get('domain', '?')}\n"
                f"┣ 📡 IP    : {r.get('ip', '?')}\n"
                f"┣ 🏢 Org   : {r.get('org', '?')}\n"
                f"┣ 📋 DNS   : {', '.join(r.get('dns', []) or ['none'])}"
            )
            await e.reply(self._box("📡 DNS RECORDS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/ssl\s+(.+)$"))
        async def ssl_cmd(e):
            dom = e.pattern_match.group(1).strip()
            async with OSINT() as o:
                r = await o.domain_info(dom)
            ssl = r.get("ssl", "No HTTPS")
            if isinstance(ssl, dict):
                txt = f"┣ 🌐 Domain: {dom}\n┣ 🔒 SSL   : Yes\n┣ 🏢 Issuer: {ssl.get('issuer', '?')}\n┣ ⏱ Expiry: {ssl.get('expiry', '?')}"
            else:
                txt = f"┣ 🌐 Domain: {dom}\n┣ 🔒 SSL   : {ssl}"
            await e.reply(self._box("🔒 SSL CHECK", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/whois\s+(.+)$"))
        async def whois_cmd(e):
            dom = e.pattern_match.group(1).strip()
            async with OSINT() as o:
                r = await o.domain_info(dom)
            txt = (
                f"┣ 🌐 Domain: {r.get('domain', '?')}\n"
                f"┣ 📡 IP    : {r.get('ip', '?')}\n"
                f"┣ 🏢 Org   : {r.get('org', '?')}\n"
                f"┣ 📋 DNS: {', '.join(r.get('dns', []) or ['none'])}"
            )
            await e.reply(self._box("🌐 WHOIS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/http_headers\s+(.+)$"))
        async def http_h(e):
            url = e.pattern_match.group(1).strip()
            if not url.startswith("http"):
                url = "http://" + url
            async with OSINT() as o:
                r = await o.http_headers(url)
            if "error" in r:
                return await e.reply(f"❌ {r['error']}")
            txt = (
                f"┣ 🌐 URL    : {url[:42]}\n"
                f"┣ 📟 Status : {r.get('code')}\n"
                f"┣ 🖥 Server : {r.get('server', '?')}\n"
                f"┣ ⚡ Powered: {r.get('powered', '?')}\n"
                f"┣ 🌐 CORS   : {r.get('cors', '?')}\n"
                f"┣ 📦 CF Ray : {r.get('cf', 'N/A')}\n"
                f"┣ 📋 CT     : {r.get('ct', '?')}"
            )
            await e.reply(self._box("📋 HTTP HEADERS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/(server|cdn)\s+(.+)$"))
        async def srv_cmd(e):
            url = e.pattern_match.group(2).strip()
            if not url.startswith("http"):
                url = "http://" + url
            async with OSINT() as o:
                r = await o.http_headers(url)
            if "error" in r:
                return
            cf = "Yes (Cloudflare)" if "cloudflare" in str(r.get("cf", "")).lower() else "No/Unknown"
            await e.reply(self._box("🖥 SERVER", f"┣ 🌐 URL  : {url[:42]}\n┣ 🖥 Server: {r.get('server', '?')}\n┣ ☁️ CDN   : {cf}"))

        @self.cl.on(events.NewMessage(pattern=r"^/bssid\s+(.+)$"))
        async def bssid_cmd(e):
            bssid = e.pattern_match.group(1).strip()
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get(f"https://api.mylnikov.org/geolocation/wifi?v=1.1&bssid={bssid}", timeout=6) as r:
                        if r.status == 200:
                            d = await r.json()
                            txt = json.dumps(d, indent=2)[:100]
                        else:
                            txt = "Not found"
            except Exception as e:
                txt = f"Lookup failed: {str(e)[:30]}"
            await e.reply(self._box("📶 BSSID", f"┣ 📡 BSSID : {bssid}\n┣ 📍 Result: {txt}"))

        @self.cl.on(events.NewMessage(pattern=r"^/network_scan\s+(.+)$"))
        async def net_scan(e):
            ip = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if t == "free":
                return await e.reply("❌ Full scan = Premium feature")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            msg = await e.reply(f"Full scanning {ip}...")
            try:
                ipaddress.ip_address(ip)
            except Exception:
                try:
                    ip = socket.gethostbyname(ip)
                except Exception:
                    return await msg.edit("❌ Invalid")
            async with OSINT() as o:
                d = await o.ip_geo(ip)
                r = await o.ip_rdns(ip)
                b = await o.ip_blocklist(ip)
                p = await o.port_scan(ip)
                tor = await o.tor_check(ip)
                a = await o.asn_lookup(ip)
            txt = (
                f"┣ 📡 IP      : {ip}\n"
                f"┣ 🌍 Country : {d.get('country', '?')}\n"
                f"┣ 🏙 City    : {d.get('city', '?')}\n"
                f"┣ 🔌 ISP    : {d.get('isp', '?')}\n"
                f"┣ 📝 PTR    : {r.get('ptr', 'none')}\n"
                f"┣ 🧅 Tor    : {'YES' if tor.get('tor') else 'No'}\n"
                f"┣ 🛡 Listed : {'Yes' if b.get('spamhaus') else 'No'}\n"
                f"┣ 🏢 ASN    : {a.get('asn', '?')}\n"
                f"┣ 🔓 Ports  : {len(p)} open\n"
                f"┃  {', '.join([f'{x[\"port\"]}/{x.get(\"service\", \"?\")}' for x in p[:5]])}"
            )
            await msg.edit(self._box("📊 FULL NETWORK SCAN", txt))

        # ==================== SOCIAL MEDIA (10) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/username\s+(.+)$"))
        async def uname_cmd(e):
            uname = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            msg = await e.reply(self._box("🔎 USERNAME HUNT", f"Scanning 30+ platforms for @{uname}..."))
            async with OSINT() as o:
                r = await o.username_hunt(uname)
            if not r:
                return await msg.edit(self._box("🔎 USERNAME HUNT", f"┣ 👤 @{uname}\n┣ ❌ No platforms found"))
            txt = f"┣ 👤 @{uname}\n┣ 📊 Found on {len(r)} platform(s)\n┃\n"
            for m in r[:15]:
                name = m["p"][:14].ljust(14)
                url = m.get("url", "")[:32]
                txt += f"┣ • {name}: {url}\n"
            await msg.edit(self._box("🔎 USERNAME HUNT — RESULTS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/(tg_info|insta|twitter|facebook|tiktok|snapchat|reddit|email_social)\s+(.+)$"))
        async def social_cmd(e):
            cmd = e.pattern_match.group(1)
            target = e.pattern_match.group(2).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)

            if cmd == "insta":
                async with OSINT() as o:
                    r = await o.insta_lookup(target)
                if r.get("found"):
                    txt = (
                        f"┣ 👤 Username : {target}\n"
                        f"┣ 📛 Name     : {r.get('full_name', '?')}\n"
                        f"┣ 📝 Bio      : {r.get('bio', '?')[:40]}\n"
                        f"┣ 📸 Posts    : {r.get('posts', 0)}\n"
                        f"┣ 👥 Followers: {r.get('followers', 0)}\n"
                        f"┣ 👣 Following: {r.get('following', 0)}\n"
                        f"┣ 🔒 Private  : {'Yes' if r.get('private') else 'No'}\n"
                        f"┣ ✅ Verified : {'Yes' if r.get('verified') else 'No'}"
                    )
                else:
                    txt = f"┣ 👤 @{target}\n┣ ❌ Not found on Instagram"
                await e.reply(self._box("📸 INSTAGRAM", txt))
                return

            async with OSINT() as o:
                r = await o.username_hunt(target)
            pm = {"tg_info": "Telegram", "insta": "Instagram", "twitter": "Twitter/X",
                  "facebook": "Facebook", "tiktok": "TikTok", "snapchat": "Snapchat",
                  "reddit": "Reddit", "email_social": "Email"}
            pn = pm.get(cmd, cmd)
            matches = [x for x in r if pn.lower() in x["p"].lower()]
            if matches:
                txt = f"┣ 👤 {target}\n┣ ✅ Found on {pn}\n┣ 🔗 {matches[0].get('url', '?')}"
            else:
                txt = f"┣ 👤 {target}\n┣ ❌ Not found on {pn}"
            await e.reply(self._box(f"👥 {pn.upper()}", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/social_scan\s+(.+)$"))
        async def social_scan(e):
            target = e.pattern_match.group(1).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if t == "free":
                return await e.reply("❌ Full social scan = Premium")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            msg = await e.reply(self._box("🔄 SOCIAL SCAN", f"Scanning for {target}..."))
            async with OSINT() as o:
                r = await o.username_hunt(target)
            if not r:
                return await msg.edit(self._box("🔄 SOCIAL SCAN", f"┣ 👤 {target}\n┣ ❌ No platforms"))
            txt = f"┣ 👤 {target}\n┣ 📊 Found on {len(r)}\n┃\n"
            for m in r[:18]:
                txt += f"┣ • {m['p'][:14].ljust(14)}: {m.get('url', '')[:30]}\n"
            await msg.edit(self._box("🔄 SOCIAL SCAN — RESULTS", txt))

        # ==================== BAN / UNBAN (11) ====================
        ban_patterns = [
            ("standard_ban", r"^/standard_ban\s+(.+)$"),
            ("max_ban", r"^/max_ban\s+(.+)$"),
            ("standard_unban", r"^/standard_unban\s+(.+)$"),
            ("max_unban", r"^/max_unban\s+(.+)$"),
            ("ban_status", r"^/ban_status\s+(.+)$"),
            ("tg_ban", r"^/tg_ban\s+(.+)$"),
            ("insta_ban", r"^/insta_ban\s+(.+)$"),
            ("fb_ban", r"^/fb_ban\s+(.+)$"),
            ("tt_ban", r"^/tt_ban\s+(.+)$"),
            ("tw_ban", r"^/tw_ban\s+(.+)$"),
            ("ban_all", r"^/ban_all\s+(.+)$"),
        ]

        for bname, bpattern in ban_patterns:
            @self.cl.on(events.NewMessage(pattern=bpattern))
            async def ban_handler(e, _bname=bname):
                target = e.pattern_match.group(1).strip()
                uid = e.sender_id
                u, t, tc = self._usr(uid)
                if not self._check_ref(uid, 1):
                    return await e.reply(self._box("🔒 LOCKED",
                        f"Need 1+ referral.\nInvite: /start\nYour code: {u.get('ref_code', '?')}"))
                if not self._check_daily(uid, tc):
                    return
                if _bname in ("max_ban", "max_unban") and not tc["max_power"]:
                    return await e.reply("❌ Max Power = Premium/VIP or 50+ refs")
                self._use_daily(uid)

                msg = await e.reply(self._box(f"🔨 {_bname.upper()}", f"Target: {target}\nWorking..."))

                async def prog(t):
                    try:
                        await msg.edit(self._box("🔨 IN PROGRESS", f"{target}\n{t}"))
                    except Exception:
                        pass

                rep = Reporter(client=self.cl, tier=t)
                rep.set_prog(prog)

                if _bname == "standard_ban":
                    o, f = await rep.wa_report(target, 10)
                elif _bname == "max_ban":
                    o, f = await rep.wa_max_power(target)
                elif _bname == "standard_unban":
                    o = await rep.wa_appeal(target, 5)
                    f = 0
                elif _bname == "max_unban":
                    o = await rep.wa_appeal(target, 30)
                    f = 0
                elif _bname == "ban_status":
                    await msg.edit(self._box("🔍 BAN STATUS",
                        "ℹ️ No public ban status API.\nCheck: whatsapp.com/contact"))
                    return
                elif _bname == "tg_ban":
                    o, f = await rep.tg_report(target)
                elif _bname in ("insta_ban", "fb_ban", "tt_ban", "tw_ban"):
                    o, f = await rep.wa_report(target, 5)
                else:  # ban_all
                    o1, f1 = await rep.wa_report(target, 10)
                    o2, f2 = await rep.tg_report(target.replace("@", ""))
                    o, f = o1 + o2, f1 + f2

                if _bname in ("standard_unban", "max_unban"):
                    st = f"✓ {o or 0} appeals sent"
                else:
                    st = f"✓ {o} | ✗ {f} | {'Done ✅' if o else 'Failed ❌'}"
                await msg.edit(self._box(f"☠️ {_bname.upper()} — COMPLETE",
                    f"┣ 📱 Target: {target}\n┣ {st}"))
                self.db.log_act(uid, target, _bname, "ban", "done")
                self.db.inc("ban_calls")

        # ==================== EMAIL & DOMAIN (9) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/(email|email_breach|email_rep|email_disposable|mx_check|email_full)\s+(.+)$"))
        async def email_handler(e):
            cmd = e.pattern_match.group(1)
            target = e.pattern_match.group(2).strip()
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            if cmd in ("email_breach", "email_rep", "email_full") and not tc["email"]:
                return await e.reply("❌ Email breach/rep = Premium feature")
            if not self._check_daily(uid, tc):
                return
            self._use_daily(uid)
            if "@" not in target:
                return await e.reply("❌ Invalid email")
            msg = await e.reply(self._box("📧 EMAIL LOOKUP", f"Scanning {target}..."))
            async with OSINT() as o:
                r = await o.email_info(target)
            txt = (
                f"┣ 📧 Email    : {target}\n"
                f"┣ 🌐 Domain   : {r.get('domain', '?')}\n"
                f"┣ 📡 MX Valid : {r.get('mx', '?')}\n"
                f"┣ 🗑 Disposable: {r.get('disposable', '?')}\n"
                f"┣ 💥 Breached : {r.get('breached', '?')}"
            )
            if cmd == "email_full":
                rd = await o.domain_info(target.split("@")[1])
                txt += f"\n┃\n┣ 🌐 Domain IP : {rd.get('ip', '?')}\n┣ 🏢 Org       : {rd.get('org', '?')}"
            await msg.edit(self._box(f"📧 {cmd.upper()} — RESULTS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/(domain|domain_dns|domain_ssl)\s+(.+)$"))
        async def domain_handler(e):
            cmd = e.pattern_match.group(1)
            target = e.pattern_match.group(2).strip()
            async with OSINT() as o:
                r = await o.domain_info(target)
            if cmd == "domain":
                ssl = r.get("ssl", "No HTTPS")
                txt = (
                    f"┣ 🌐 Domain: {r.get('domain', '?')}\n"
                    f"┣ 📡 IP    : {r.get('ip', '?')}\n"
                    f"┣ 🏢 Org   : {r.get('org', '?')}\n"
                    f"┣ 📋 DNS   : {', '.join(r.get('dns', []) or ['none'])}"
                )
                if isinstance(ssl, dict):
                    txt += f"\n┣ 🔒 SSL     : Yes\n┣ 🏢 Issuer  : {ssl.get('issuer', '?')}\n┣ ⏱ Expiry  : {ssl.get('expiry', '?')}"
                else:
                    txt += f"\n┣ 🔒 SSL     : {ssl}"
                await e.reply(self._box("🌐 DOMAIN INFO", txt))
            elif cmd == "domain_dns":
                await e.reply(self._box("📡 DOMAIN DNS",
                    f"┣ 🌐 {r.get('domain', '?')}\n┣ 📡 {r.get('ip', '?')}\n┣ 📋 {', '.join(r.get('dns', []) or ['none'])}"))
            else:  # domain_ssl
                ssl = r.get("ssl", "No HTTPS")
                if isinstance(ssl, dict):
                    txt = f"┣ 🌐 {target}\n┣ 🔒 Issuer: {ssl.get('issuer', '?')}\n┣ ⏱ Expiry: {ssl.get('expiry', '?')}"
                else:
                    txt = f"┣ 🌐 {target}\n┣ 🔒 {ssl}"
                await e.reply(self._box("🔒 DOMAIN SSL", txt))

        # ==================== ADMIN (12) ====================
        @self.cl.on(events.NewMessage(pattern=r"^/stats$"))
        async def stats(e):
            uid = e.sender_id
            u, t, tc = self._usr(uid)
            s = self.db.get_stats()
            all_u = self.db.all_users()
            cnt = self.db.count_by_tier()
            await e.reply(self._box("📊 STATS",
                f"┣ ⏱ Uptime : {self._upt()}\n"
                f"┣ 💎 Tier  : {t.upper()}\n"
                f"┣ 📊 Daily : {u.get('daily', 0)}/{tc['d']}\n┃\n"
                f"┣ 👥 Users : {len(all_u)}\n"
                f"┣ ┃ {' | '.join([f'{t2.upper()}:{c}' for t2, c in cnt])}\n┃\n"
                f"┣ 📊 Global: WA={s.get('wa_sent', 0)}, TG={s.get('tg_sent', 0)}, "
                f"Ops={s.get('wa_sent', 0) + s.get('tg_sent', 0)}"
            ))

        @self.cl.on(events.NewMessage(pattern=r"^/users$"))
        async def users(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            all_u = self.db.all_users()
            cnt = self.db.count_by_tier()
            txt = f"┣ 👥 Total: {len(all_u)}\n┃\n"
            for t2, c in cnt:
                txt += f"┣ {t2.upper().ljust(10)}: {c}\n"
            txt += f"\n┣ 👑 Owners: {', '.join(str(o) for o in OWNER_IDS)}"
            await e.reply(self._box("👥 USERS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/broadcast\s+(.+)$"))
        async def bcast(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            content = e.pattern_match.group(1).strip()
            m = await e.reply(self._box("📢 BROADCAST", "Sending..."))
            all_u = self.db.all_users()
            sent = 0
            for u in all_u:
                try:
                    await self.cl.send_message(u[0], f"📢 {content}")
                    sent += 1
                    await asyncio.sleep(0.33)
                except Exception:
                    pass
            await m.edit(self._box("📢 BROADCAST", f"Sent to {sent} users"))

        @self.cl.on(events.NewMessage(pattern=r"^/addadmin\s+(\d+)$"))
        async def addadmin(e):
            uid = e.sender_id
            if uid not in OWNER_IDS:
                return
            target = int(e.pattern_match.group(1))
            self.db.add_admin(target)
            await e.reply(self._box("👑 ADMIN", f"┣ 👤 {target}\n┣ ✅ Admin added"))

        @self.cl.on(events.NewMessage(pattern=r"^/deladmin\s+(\d+)$"))
        async def deladmin(e):
            uid = e.sender_id
            if uid not in OWNER_IDS:
                return
            target = int(e.pattern_match.group(1))
            if target in OWNER_IDS:
                return
            self.db.del_admin(target)
            await e.reply(self._box("👑 ADMIN", f"┣ 👤 {target}\n┣ ✅ Admin removed"))

        @self.cl.on(events.NewMessage(pattern=r"^/admin_list$"))
        async def admin_list(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            admins = self.db.list_admins()
            txt = f"┣ 👑 Owners: {', '.join(str(o) for o in OWNER_IDS)}\n"
            txt += f"┣ 👤 Admins: {', '.join(str(a) for a in admins) if admins else 'None (only owners)'}"
            await e.reply(self._box("👑 ADMIN LIST", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/addprem\s+(\d+)(?:\s+(premium|vip))?$"))
        async def addprem(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            target = int(e.pattern_match.group(1))
            tier = e.pattern_match.group(2) or "premium"
            self.db.set_tier(target, tier, uid)
            await e.reply(self._box("💎 PREMIUM", f"┣ 👤 {target}\n┣ 💎 {tier.upper()}\n┣ ✅ Active"))

        @self.cl.on(events.NewMessage(pattern=r"^/delprem\s+(\d+)$"))
        async def delprem(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            target = int(e.pattern_match.group(1))
            self.db.set_tier(target, "free", uid)
            await e.reply(self._box("💎 REMOVED", f"┣ 👤 {target}\n┣ ✅ Tier reset to Free"))

        @self.cl.on(events.NewMessage(pattern=r"^/premium_list$"))
        async def prem_list(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            all_u = self.db.all_users()
            p = [u for u in all_u if u[1] in ("premium", "vip")]
            if not p:
                return await e.reply(self._box("💎 PREMIUM LIST", "No premium users"))
            txt = ""
            for u in p:
                txt += f"┣ {u[0]} — {u[1].upper()}\n"
            await e.reply(self._box(f"💎 PREMIUM ({len(p)})", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/export$"))
        async def export_cmd(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            csv_data = self.db.export_csv()
            await e.reply(f"```csv\n{csv_data[:3500]}\n```")

        @self.cl.on(events.NewMessage(pattern=r"^/logs(\s+.+)?$"))
        async def logs_cmd(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            q = e.pattern_match.group(1).strip() if e.pattern_match and e.pattern_match.group(1) else ""
            logs_data = self.db.search_logs(q) if q else self.db.conn.execute(
                "SELECT * FROM logs ORDER BY ts DESC LIMIT 20"
            ).fetchall()
            if not logs_data:
                return await e.reply(self._box("📋 LOGS", "No logs found"))
            txt = ""
            for row in logs_data[:15]:
                txt += f"┣ {row['ts'][:19]} | {row['uid']} | {row['target'][:15]} | {row['ttype']}\n"
            await e.reply(self._box(f"📋 LOGS ({len(logs_data)})", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/admin_panel$"))
        async def admin_panel(e):
            uid = e.sender_id
            if not self.db.is_admin(uid):
                return
            await e.reply(self._box("⚙️ ADMIN PANEL",
                "📊 /stats — Bot Stats\n👥 /users — User Count\n📢 /broadcast — Broadcast\n"
                "👑 /addadmin — Add Admin\n❌ /deladmin — Remove Admin\n📋 /admin_list — List Admins\n"
                "💎 /addprem — Add Premium\n❌ /delprem — Remove Premium\n📊 /premium_list — Premium Users\n"
                "📤 /export — Export CSV\n📋 /logs — View Logs\n↩️ /menu — Back"))

        # ==================== REF / HELP / CANCEL ====================
        @self.cl.on(events.NewMessage(pattern=r"^/ref$"))
        async def ref_cmd(e):
            uid = e.sender_id
            u = self.db.get_user(uid)
            rc = u.get("ref_code", "?")
            txt = (
                f"┣ 🔗 Code  : {rc}\n"
                f"┣ 👥 Count : {u.get('referrals', 0)}\n┃\n"
                + (f"┣ 🚧 Need {max(0, 1 - u.get('referrals', 0))} more for Standard\n" if u.get('referrals', 0) < 1 else "")
                + (f"┣ 🚧 Need {max(0, 50 - u.get('referrals', 0))} more for Max Power\n" if u.get('referrals', 0) < 50 and u['tier'] == 'free' else "")
                + "┃\n┣ 📌 1 ref = Standard access\n┣ 📌 50 refs = Max Power\n"
                + "┣ 📌 Premium bypasses all ref requirements\n┣ 📌 DM @lordsatanus666 for premium"
            )
            await e.reply(self._box("👥 MY REFERRALS", txt))

        @self.cl.on(events.NewMessage(pattern=r"^/help$"))
        async def help_cmd(e):
            await e.reply(self._box("📖 HELP",
                "BROKER x BAN — v5.0\n━━━━━━━━━━━━━━━━━\n"
                "📱 Phone (15) — Inspect, carrier, OSINT\n"
                "🌐 IP/Net (14) — GeoIP, DNS, ports, SSL\n"
                "👥 Social (10) — Username hunt 30+ platforms\n"
                "🔨 Ban/Unban (11) — WA, TG, IG, FB, TT, TW\n"
                "📧 Email (9) — Breach, MX, SSL, WHOIS\n"
                "⚙️ Admin (12) — Manage users & tiers\n\n"
                "💎 Free → Premium → VIP\n"
                "👥 1 ref → Standard | 50 refs → Max Power\n"
                f"📢 {CHANNEL}\n👤 {DEV_USER}"))

        @self.cl.on(events.NewMessage(pattern=r"^/cancel$"))
        async def cancel(e):
            await e.reply(self._box("❌ CANCELLED", "Operation stopped"))

        # ==================== CATEGORY SHORTCUTS ====================
        category_cmds = {
            "phone": ("📱 PHONE TOOLS (15)",
                "/inspect /wa_check /carrier /line_type /country_code\n/phone_score /phone_port /signal_check\n/viber_check /tg_account /wa_avatar\n/phone_deep /sms_gateway /phone_email /phone_osint\n\n↩️ /menu"),
            "ip": ("🌐 IP & NETWORK (14)",
                "/ip /ip_reverse /ip_blocklist /tor_check\n/asn /portscan /dns /ssl /whois\n/http_headers /server /cdn /bssid /network_scan\n\n↩️ /menu"),
            "social": ("👥 SOCIAL MEDIA (10)",
                "/username /tg_info /insta /twitter\n/facebook /tiktok /snapchat /reddit /email_social /social_scan\n\n↩️ /menu"),
            "ban": ("🔨 BAN / UNBAN (11)",
                "/standard_ban /max_ban /standard_unban\n/max_unban /ban_status /tg_ban /insta_ban\n/fb_ban /tt_ban /tw_ban /ban_all\n\n↩️ /menu"),
            "email": ("📧 EMAIL & DOMAIN (9)",
                "/email /email_breach /email_rep /domain\n/domain_dns /domain_ssl /email_disposable\n/mx_check /email_full\n\n↩️ /menu"),
            "admin": ("⚙️ ADMIN PANEL",
                "/stats /users /broadcast\n/addadmin /deladmin /admin_list\n/addprem /delprem /premium_list /export /logs\n\n↩️ /menu"),
        }

        for cat_name, (cat_title, cat_content) in category_cmds.items():
            @self.cl.on(events.NewMessage(pattern=rf"^/{cat_name}$"))
            async def cat_shortcut(e, __t=cat_title, __c=cat_content):
                await e.reply(self._box(__t, __c))

        # ==================== /id ====================
        @self.cl.on(events.NewMessage(pattern=r"^/id$"))
        async def id_cmd(e):
            uid = e.sender_id
            await e.reply(self._box("🆔 USER ID", f"┣ 🆔 Your ID: {uid}\n┣ 🤖 Bot ID: {(await self.cl.get_me()).id}"))

    # ═══════════════════════════════════════════════════════════════════════
    #  LIFECYCLE
    # ═══════════════════════════════════════════════════════════════════════

    async def start(self):
        log.info("☠️ BROKER x BAN v5.0 — Initializing")
        await self.cl.start(bot_token=BOT_TOKEN)
        me = await self.cl.get_me()
        log.info(f"✅ Bot online: @{me.username or '?'} (ID: {me.id})")
        log.info(f"👑 Owners: {OWNER_IDS}")
        await self.cl.run_until_disconnected()

    async def stop(self):
        log.info("Shutting down...")
        await self.cl.disconnect()


# ═══════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════

async def main():
    bot = BroBot()
    try:
        await bot.start()
    except KeyboardInterrupt:
        log.info("Interrupted by user")
    except Exception as e:
        log.critical("Fatal error: %s", e, exc_info=True)
    finally:
        await bot.stop()

if __name__ == "__main__":
    asyncio.run(main())