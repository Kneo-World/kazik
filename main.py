import os, json, hmac, hashlib, logging, random, time, re, uuid, math, asyncio, contextvars
import aiohttp
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional

import firebase_admin
from firebase_admin import credentials, db as fbdb
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import LabeledPrice, BufferedInputFile

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("brainrots")
DEMO_MODE = contextvars.ContextVar("brainfun_demo_mode", default=False)

BOT_TOKEN = (os.getenv("BOT_TOKEN") or "").strip()
WEBHOOK_URL = (os.getenv("WEBHOOK_URL") or "").strip().rstrip("/")
RENDER_URL = (os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
FIREBASE_DB_URL = os.getenv("FIREBASE_DB_URL", "https://casemine-online-default-rtdb.europe-west1.firebasedatabase.app")
ALLOWED_ORIGINS = [o.strip() for o in (os.getenv("ALLOWED_ORIGINS") or "*").split(",") if o.strip()]

BOT_USERNAME = "Brain_Funbot"
INIT_DATA_MAX_AGE = 24 * 3600

HARDCODED_ADMIN_IDS = {6636765626, 8364667153}

RARITIES = {
    "common":    {"id":"common","name":"Common","color":"#6b7280"},
    "uncommon":  {"id":"uncommon","name":"Uncommon","color":"#22c55e"},
    "rare":      {"id":"rare","name":"Rare","color":"#3b82f6"},
    "epic":      {"id":"epic","name":"Epic","color":"#a855f7"},
    "legendary": {"id":"legendary","name":"Legendary","color":"#f59e0b"},
}

DEFAULT_ITEMS = [
    {"id":"trios",    "name":"Los Trios",           "price":4,     "rarity":"common",    "img":"assets/brainrots/los_trios.png", "emoji":"🥉"},
    {"id":"rot67",    "name":"67",                  "price":5,     "rarity":"common",    "img":"assets/brainrots/67.png", "emoji":"6️⃣7️⃣"},
    {"id":"hammy",    "name":"Spinny Hammy",        "price":5,     "rarity":"uncommon",  "img":"assets/brainrots/spinny_hammy.png", "emoji":"🐹"},
    {"id":"candyslap","name":"Candy Slap",          "price":7,     "rarity":"uncommon",  "img":"assets/brainrots/CandySlap.png", "emoji":"🍬"},
    {"id":"noobinis", "name":"Los Noobinis",        "price":5,     "rarity":"rare",      "img":"assets/brainrots/Los_Noobinis.png", "emoji":"🤡"},
    {"id":"tangtang", "name":"Tang Tang Keletang",  "price":17,    "rarity":"rare",      "img":"assets/brainrots/TangTangKeletang.png", "emoji":"🦴"},
    {"id":"lagrande", "name":"La Grande",           "price":9,     "rarity":"epic",      "img":"assets/brainrots/La_Grande_Combinasion.png", "emoji":"🇫🇷"},
    {"id":"tictac",   "name":"Tictac Sahur",        "price":12,    "rarity":"epic",      "img":"assets/brainrots/Tictac-Sahur.png", "emoji":"🕒"},
    {"id":"bacuru",   "name":"Bacuru and Egguru",   "price":6,     "rarity":"epic",      "img":"assets/brainrots/Bacuru_and_Egguru.png", "emoji":"🥚"},
    {"id":"los67",    "name":"Los 67",              "price":6,     "rarity":"epic",      "img":"assets/brainrots/Los_67.png", "emoji":"🎲"},
    {"id":"yinyang",  "name":"Yin Yang Slap",       "price":17,    "rarity":"legendary", "img":"assets/brainrots/YinYangSlap.png", "emoji":"☯️"},
    {"id":"burguro",     "name":"Burguro & Fryuro",     "price":90,    "rarity":"epic",      "img":"assets/brainrots/Burguro_And_Fryuro.webp", "emoji":"🍔"},
    {"id":"capitano",    "name":"Capitano Moby",        "price":125,   "rarity":"legendary", "img":"assets/brainrots/Capitano_Moby.webp", "emoji":"🐋"},
    {"id":"cashcard",    "name":"Cash or Card",         "price":63,    "rarity":"rare",      "img":"assets/brainrots/Cash_or_Card_New.webp", "emoji":"💳"},
    {"id":"cerberus",    "name":"Cerberus",             "price":125,   "rarity":"epic",      "img":"assets/brainrots/Cerberus.webp", "emoji":"🐕"},
    {"id":"dragon",      "name":"Dragon Cannelloni",    "price":1067,  "rarity":"epic",      "img":"assets/brainrots/Dragon_Cannelloni.webp", "emoji":"🐉"},
    {"id":"esok",        "name":"Esok Sekolah",         "price":16,    "rarity":"uncommon",  "img":"assets/brainrots/Esok_Sekolah.webp", "emoji":"🎒"},
    {"id":"garama",      "name":"Garamadundung",        "price":64,    "rarity":"rare",      "img":"assets/brainrots/Garamadundung.webp", "emoji":"🥁"},
    {"id":"hydra",       "name":"Hydra Serpent",        "price":350,   "rarity":"epic",      "img":"assets/brainrots/Hydra_Serpent.webp", "emoji":"🐍"},
    {"id":"ketchuru",    "name":"Ketchuru",             "price":29,    "rarity":"rare",      "img":"assets/brainrots/Ketchuru.webp", "emoji":"🍅"},
    {"id":"ketupat",     "name":"Ketupat Kepat",        "price":28,    "rarity":"uncommon",  "img":"assets/brainrots/KetupatKepat.webp", "emoji":"🍚"},
    {"id":"lassis",      "name":"Las Sis",              "price":14,    "rarity":"epic",      "img":"assets/brainrots/Las_Sis.webp", "emoji":"👭"},
    {"id":"meowl",       "name":"Meowl",                "price":14154, "rarity":"legendary", "img":"assets/brainrots/Meowl.webp", "emoji":"🦉"},
    {"id":"mmcat",       "name":"Money Money Cat",      "price":29,    "rarity":"legendary", "img":"assets/brainrots/Money_Money_Cat.webp", "emoji":"💰"},
    {"id":"mmpuggy",     "name":"Money Money Puggy",    "price":28,    "rarity":"legendary", "img":"assets/brainrots/Money_Money_Puggy.webp", "emoji":"💵"},
    {"id":"pavone",      "name":"Pavoneroventoliero",   "price":38,    "rarity":"epic",      "img":"assets/brainrots/Pavoneroventoliero.webp", "emoji":"🦚"},
    {"id":"hotspot",     "name":"Pot Hotspot",          "price":14,    "rarity":"uncommon",  "img":"assets/brainrots/Pot_Hotspot.webp", "emoji":"🍲"},
    {"id":"strawberry",  "name":"Strawberry Elephant",  "price":15067, "rarity":"legendary", "img":"assets/brainrots/Strawberry_Elephant.webp", "emoji":"🍓"},
    {"id":"skibidi",     "name":"Skibidi Toilet",       "price":13229, "rarity":"legendary", "img":"assets/brainrots/skibidi_toilet.png", "emoji":"🚽"},
    {"id":"pegas",       "name":"Pegasus",              "price":5000,  "rarity":"legendary", "img":"assets/brainrots/pegas.webp", "emoji":"🦄"},
]

DEFAULT_SECTIONS = [
    {"id": "free_cases",   "name": "Free Cases", "order": 0, "icon": "🆓"},
    {"id": "shop",         "name": "Магазин",    "order": 1, "icon": "🛒"},
    {"id": "allin_section","name": "ALL IN",     "order": 2, "icon": "🎰"},
]

DEFAULT_CASES = {
    "free":    {"id":"free","name":"Ежедневный","section":"free_cases","price":0,"img":"assets/cases/free.png","emoji":"🎁","order":0,
                "coinChance":70,"coins":[{"amount":1,"weight":50},{"amount":2,"weight":30},{"amount":3,"weight":20}],
                "items":[{"id":"trios","weight":100}]},
    "user":    {"id":"user","name":"Кейс за Юз","section":"free_cases","price":0,"img":"assets/cases/user.jpg","emoji":"👤","order":1,
                "coinChance":30,"coins":[{"amount":3,"weight":100}],
                "items":[{"id":"trios","weight":30},{"id":"rot67","weight":30},{"id":"hammy","weight":20},{"id":"candyslap","weight":20}]},
    "referral":{"id":"referral","name":"Реферальный кейс","section":"free_cases","price":0,"img":"assets/cases/user.jpg","emoji":"🎟️","order":2,
                "coinChance":30,"coins":[{"amount":3,"weight":100}],
                "items":[{"id":"trios","weight":30},{"id":"rot67","weight":30},{"id":"hammy","weight":20},{"id":"candyslap","weight":20}]},
    "starter": {"id":"starter","name":"Стартер","section":"shop","price":10,"img":"assets/cases/base.png","emoji":"📦","order":0,
                "coinChance":0,"coins":[],
                "items":[{"id":"trios","weight":20},{"id":"rot67","weight":15},{"id":"hammy","weight":15},{"id":"candyslap","weight":10},
                         {"id":"tictac","weight":20},{"id":"esok","weight":15},{"id":"ketchuru","weight":4.9},{"id":"burguro","weight":0.1}]},
    "meme":    {"id":"meme","name":"Мемный","section":"shop","price":50,"img":"assets/cases/bro.png","emoji":"💎","order":1,
                "coinChance":0,"coins":[],
                "items":[{"id":"tictac","weight":20},{"id":"ketupat","weight":20},{"id":"pavone","weight":20},
                         {"id":"cashcard","weight":30},{"id":"garama","weight":8.8},{"id":"burguro","weight":1},{"id":"capitano","weight":0.2}]},
    "zoo":     {"id":"zoo","name":"Зоопарк","section":"shop","price":100,"img":"assets/cases/allin.png","emoji":"🦁","order":2,
                "coinChance":0,"coins":[],
                "items":[{"id":"ketchuru","weight":20},{"id":"pavone","weight":20},{"id":"garama","weight":20},
                         {"id":"cerberus","weight":35},{"id":"hydra","weight":4.9},{"id":"dragon","weight":0.099},{"id":"skibidi","weight":0.001}]},
    "mafia":   {"id":"mafia","name":"Мафия","section":"shop","price":250,"img":"assets/cases/user.jpg","emoji":"💼","order":3,
                "coinChance":0,"coins":[],
                "items":[{"id":"garama","weight":20},{"id":"burguro","weight":20},{"id":"capitano","weight":20},
                         {"id":"hydra","weight":38},{"id":"dragon","weight":1.95},{"id":"skibidi","weight":0.04},{"id":"meowl","weight":0.009},{"id":"strawberry","weight":0.001}]},
    "allin":   {"id":"allin","name":"ALL IN","section":"allin_section","price":29,"img":"assets/cases/allin.png","emoji":"🎰","order":0,
                "coinChance":0,"coins":[],
                "items":[{"id":"trios","weight":99.9},{"id":"skibidi","weight":0.1}]},
}

EVENT_TYPES = {
    "miniboost": {"name": "Минибуст", "multiplier": 1.5, "color": "#22c55e", "img": "assets/brainrots/Default_Mutation_Icon.webp"},
    "gold":      {"name": "Голд",     "multiplier": 2.0, "color": "#fbbf24", "img": "assets/brainrots/Gold_Mutation_Icon.webp"},
    "diamond":   {"name": "Алмаз",    "multiplier": 3.0, "color": "#06b6d4", "img": "assets/brainrots/Diamond_Mutation_Icon.webp"},
    "bloody":    {"name": "Кровавый", "multiplier": 4.0, "color": "#dc2626", "img": "assets/brainrots/Bloodrot_Mutation_Icon.webp"},
}

STARS_PACKAGES = {
    "p10":  {"stars":10,  "coins":15,   "bonus":0},
    "p25":  {"stars":25,  "coins":37,   "bonus":0},
    "p50":  {"stars":50,  "coins":75,   "bonus":0},
    "p100": {"stars":100, "coins":150,  "bonus":0},
    "p250": {"stars":250, "coins":375,  "bonus":0},
    "p500": {"stars":500, "coins":750,  "bonus":0},
}

FREE_COOLDOWN_MS = 24 * 3600 * 1000
USER_COOLDOWN_MS = 12 * 3600 * 1000
MAX_UPGRADE_CHANCE = 95.0
MAX_MULTIPLIER = 5
MAX_UPG_INPUTS = 5
MAX_COINFLIP_BET = 1_000_000
MAX_GIVE_COINS = 10_000_000
MAX_EVENT_MINUTES = 60 * 24 * 7
MAX_PROMO_REWARD = 1_000_000
MAX_PROMO_USES = 1_000_000

DEFAULT_WITHDRAWABLE = {"garama", "burguro", "pegas", "cerberus", "dragon", "skibidi", "meowl", "strawberry"}

REFERRAL_WITHDRAW_COOLDOWN_MS = 3 * 24 * 60 * 60 * 1000
REFERRAL_LEVELS = [
    {"level": 1, "invited": 0,   "pct": 10},
    {"level": 2, "invited": 10,  "pct": 25},
    {"level": 3, "invited": 30,  "pct": 30},
    {"level": 4, "invited": 75,  "pct": 35},
    {"level": 5, "invited": 150, "pct": 40},
    {"level": 6, "invited": 300, "pct": 45},
    {"level": 7, "invited": 600, "pct": 50},
]

def init_firebase():
    raw = os.getenv("FIREBASE_CRED_JSON")
    if not raw:
        log.error("FIREBASE_CRED_JSON is missing!")
        return False
    try:
        cred_dict = json.loads(raw)
        if "private_key" in cred_dict:
            cred_dict["private_key"] = cred_dict["private_key"].replace("\\n", "\n")
        if not firebase_admin._apps:
            firebase_admin.initialize_app(
                credentials.Certificate(cred_dict),
                {"databaseURL": FIREBASE_DB_URL},
            )
        log.info("Firebase initialized successfully.")
        return True
    except Exception as e:
        log.exception("Firebase init error: %s", e)
        return False

FIREBASE_OK = init_firebase()

def get_items_dict() -> dict:
    if not FIREBASE_OK:
        return {i["id"]: i for i in DEFAULT_ITEMS}
    try:
        overrides = fbdb.reference("meta/items_overrides").get() or {}
        extra = fbdb.reference("meta/items_extra").get() or {}
        final_dict = {}
        for item in DEFAULT_ITEMS:
            base_item = dict(item)
            if base_item["id"] in overrides:
                ovr = overrides[base_item["id"]]
                if "price" in ovr: base_item["price"] = int(ovr["price"])
                if "rarity" in ovr: base_item["rarity"] = ovr["rarity"]
                if "name" in ovr: base_item["name"] = ovr["name"]
                if "img" in ovr: base_item["img"] = ovr["img"]
                if "emoji" in ovr: base_item["emoji"] = ovr["emoji"]
                if ovr.get("deleted"): continue
            final_dict[base_item["id"]] = base_item
        for iid, it in extra.items():
            if isinstance(it, dict) and not it.get("deleted"):
                final_dict[iid] = {
                    "id": iid, "name": it.get("name", iid),
                    "price": int(it.get("price", 1)),
                    "rarity": it.get("rarity", "common"),
                    "img": it.get("img", ""), "emoji": it.get("emoji", "🧠"),
                }
        mutations = fbdb.reference("meta/mutations").get() or {}
        item_mutations = fbdb.reference("meta/item_mutations").get() or {}
        for iid, item in final_dict.items():
            assigned = item_mutations.get(iid, {}) if isinstance(item_mutations, dict) else {}
            mids = list(assigned.keys()) if isinstance(assigned, dict) else (assigned if isinstance(assigned, list) else [])
            item["mutations"] = [dict({"id": mid}, **mutations[mid]) for mid in mids if mid in mutations and isinstance(mutations[mid], dict)]
        return final_dict
    except Exception as e:
        log.error(f"Error loading items from DB: {e}")
        return {i["id"]: i for i in DEFAULT_ITEMS}

def get_cases_dict() -> dict:
    if not FIREBASE_OK:
        return {cid: dict(c) for cid, c in DEFAULT_CASES.items()}
    try:
        db_cases = fbdb.reference("meta/cases").get() or {}
        final = {}
        for cid, c in DEFAULT_CASES.items():
            base = dict(c)
            if cid in db_cases and isinstance(db_cases[cid], dict):
                ovr = db_cases[cid]
                for k, v in ovr.items():
                    if v is None: continue
                    base[k] = v
                if ovr.get("deleted"): continue
            # Older Firebase records may still point to user.png, which is absent
            # from the deployed assets; Render logs confirm user.jpg is present.
            if str(base.get("img") or "").endswith("/user.png"):
                base["img"] = str(base["img"])[:-len("user.png")] + "user.jpg"
            final[cid] = base
        for cid, c in db_cases.items():
            if cid not in DEFAULT_CASES and isinstance(c, dict) and not c.get("deleted"):
                final[cid] = c
        return final
    except Exception as e:
        log.error(f"Error loading cases: {e}")
        return {cid: dict(c) for cid, c in DEFAULT_CASES.items()}

def get_sections_list() -> list:
    if not FIREBASE_OK:
        return [dict(s) for s in DEFAULT_SECTIONS]
    try:
        db_sections = fbdb.reference("meta/sections").get() or {}
        final = {}
        for s in DEFAULT_SECTIONS:
            base = dict(s)
            if s["id"] in db_sections and isinstance(db_sections[s["id"]], dict):
                ovr = db_sections[s["id"]]
                for k, v in ovr.items():
                    if v is None: continue
                    base[k] = v
                if ovr.get("deleted"): continue
            final[s["id"]] = base
        for sid, s in db_sections.items():
            if sid not in {x["id"] for x in DEFAULT_SECTIONS} and isinstance(s, dict) and not s.get("deleted"):
                final[sid] = s
        return sorted(final.values(), key=lambda x: x.get("order", 999))
    except Exception as e:
        log.error(f"Error loading sections: {e}")
        return [dict(s) for s in DEFAULT_SECTIONS]

def get_withdrawable_ids() -> set:
    if not FIREBASE_OK: return set(DEFAULT_WITHDRAWABLE)
    try:
        data = fbdb.reference("meta/withdrawable_items").get()
        if isinstance(data, list): return set(data)
        if isinstance(data, dict): return set(k for k,v in data.items() if v)
        return set(DEFAULT_WITHDRAWABLE)
    except Exception: return set(DEFAULT_WITHDRAWABLE)

def get_garama_price() -> int:
    """Current Garama price; reads item overrides from Firebase each time."""
    try:
        item = get_items_dict().get("garama") or {}
        return max(1, int(item.get("price", 1)))
    except Exception:
        return 1

def get_user_qualifying_deposit_value(uid: str, data: dict | None = None) -> int:
    """Approved brainrot deposits count toward referral cash-out eligibility.

    Current requests are stored in deposit_total_value atomically. Older approved
    requests are added from the request history so prior deposits are not lost.
    """
    data = data or get_user_data(uid) or _default_user()
    total = int(data.get("deposit_total_value", 0) or 0)
    processed = data.get("processed_deposit_requests", {}) or {}
    if not FIREBASE_OK:
        return total
    try:
        all_requests = fbdb.reference("deposit_requests").get() or {}
        for rid, req in all_requests.items():
            if not isinstance(req, dict) or str(req.get("user_uid") or "") != str(uid):
                continue
            if req.get("status") != "approved" or str(rid) in processed:
                continue
            if req.get("cancelled"):
                continue
            saved_value = int(req.get("base_value", 0) or 0)
            if saved_value <= 0:
                rows = req.get("items") or [{"item_price": req.get("item_price", 0), "quantity": 1}]
                saved_value = sum(max(0, int(row.get("item_price", 0) or 0)) * max(1, int(row.get("quantity", 1) or 1)) for row in rows if isinstance(row, dict))
            total += saved_value
    except Exception:
        log.exception("Could not read legacy deposit history for uid=%s", uid)
    return total


def get_withdrawal_deposit_status(uid: str, data: dict | None = None) -> dict:
    """Eligibility for withdrawing brainrots: approved brainrot deposits >= 2 Garama."""
    deposited = get_user_qualifying_deposit_value(uid, data)
    required = get_garama_price() * 2
    return {
        "deposit_value": int(deposited),
        "deposit_required": int(required),
        "deposit_remaining": max(0, int(required) - int(deposited)),
        "withdraw_unlocked": int(deposited) >= int(required),
    }


def get_depositable_ids() -> set:
    garama_price = get_garama_price()
    fallback = {i["id"] for i in get_items_dict().values() if int(i.get("price", 0)) >= garama_price}
    if not FIREBASE_OK: return fallback
    try:
        data = fbdb.reference("meta/depositable_items").get()
        if isinstance(data, list): return set(data)
        if isinstance(data, dict): return set(k for k,v in data.items() if v)
        return fallback
    except Exception: return fallback

def get_medals_dict() -> dict:
    if not FIREBASE_OK: return {}
    try:
        medals = fbdb.reference("meta/medals").get() or {}
        return {mid: m for mid, m in medals.items() if isinstance(m, dict)}
    except Exception: return {}

def get_user_medals(uid: str) -> list:
    if not FIREBASE_OK: return []
    try:
        user_medal_ids = fbdb.reference(f"users/{uid}/medals").get() or {}
        all_medals = get_medals_dict()
        result = []
        for mid, val in user_medal_ids.items():
            if val and mid in all_medals:
                result.append({"id": mid, **all_medals[mid]})
        return result
    except Exception: return []

def get_dynamic_admin_ids() -> set:
    if not FIREBASE_OK: return set()
    try:
        data = fbdb.reference("meta/admins").get() or {}
        return {int(k) for k in data.keys()}
    except Exception: return set()

def is_admin(user) -> bool:
    try:
        uid = int(user["id"])
        return uid in HARDCODED_ADMIN_IDS or uid in get_dynamic_admin_ids()
    except Exception:
        return False

def user_ref(uid: str):
    suffix = "/demo" if DEMO_MODE.get() else ""
    return fbdb.reference(f"users/{uid}{suffix}")


def log_user_activity(uid: str, action: str, details: dict | None = None):
    """Store a compact, private activity history. Demo activity stays inside demo data."""
    if not FIREBASE_OK:
        return
    try:
        row = {"action": str(action)[:40], "details": details or {}, "ts": int(time.time() * 1000)}
        if DEMO_MODE.get():
            fbdb.reference(f"users/{uid}/demo/activity").push(row)
        else:
            fbdb.reference(f"user_activity/{uid}").push(row)
    except Exception:
        log.exception("Could not save activity uid=%s action=%s", uid, action)


def tiktok_config() -> dict:
    try:
        cfg = fbdb.reference("meta/config/tiktokers").get() or {} if FIREBASE_OK else {}
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


def add_referral_event(uid: str, amount: int, title: str, description: str, kind: str):
    if amount <= 0 or not FIREBASE_OK:
        return
    now = int(time.time() * 1000)
    def upd(d):
        d["ref_pending_earnings"] = int(d.get("ref_pending_earnings", 0) or 0) + amount
        d["ref_earnings"] = int(d.get("ref_earnings", 0) or 0) + amount
        stats = d.setdefault("stats", {})
        stats["coinsReferralEarned"] = int(stats.get("coinsReferralEarned", 0) or 0) + amount
        stats["totalEarned"] = int(stats.get("totalEarned", 0) or 0) + amount
        events = d.setdefault("referral_events", {})
        event_id = "re_" + uuid.uuid4().hex[:12]
        events[event_id] = {"id": event_id, "amount": amount, "title": str(title)[:120],
                            "description": str(description)[:240], "kind": kind, "ts": now}
        # Keep the last 500 entries per account.
        if len(events) > 500:
            ordered = sorted(events.items(), key=lambda kv: int((kv[1] or {}).get("ts", 0)))
            for old_id, _ in ordered[:len(events)-500]: events.pop(old_id, None)
        return d
    atomic_update(uid, upd)


def apply_tiktoker_deposit_commission(invited_uid: str, base_value: int, request_id: str):
    """Pay the configured TikToker share once for each approved deposit request."""
    if DEMO_MODE.get() or base_value <= 0 or not FIREBASE_OK:
        return
    try:
        invited = get_user_data(invited_uid, strict=True) or {}
        ref_uid = str(invited.get("invited_by") or "")
        if not ref_uid:
            return
        creator = get_user_data(ref_uid, strict=True) or {}
        if not creator.get("is_tiktoker"):
            return
        cfg = tiktok_config()
        if not cfg.get("deposit_share_enabled"):
            return
        pct = max(0.0, min(100.0, float(cfg.get("deposit_share_pct", 0) or 0)))
        amount = int(base_value * pct / 100)
        if amount <= 0:
            return
        now = int(time.time() * 1000)
        marker = str(request_id)
        def upd(d):
            paid = d.setdefault("tiktoker_deposit_paid", {})
            if marker in paid:
                return None
            paid[marker] = now
            d["ref_pending_earnings"] = int(d.get("ref_pending_earnings", 0) or 0) + amount
            d["ref_earnings"] = int(d.get("ref_earnings", 0) or 0) + amount
            stats = d.setdefault("stats", {})
            stats["coinsReferralEarned"] = int(stats.get("coinsReferralEarned", 0) or 0) + amount
            stats["totalEarned"] = int(stats.get("totalEarned", 0) or 0) + amount
            events = d.setdefault("referral_events", {})
            eid = "re_" + uuid.uuid4().hex[:12]
            events[eid] = {"id": eid, "amount": amount, "title": "Бонус TikToker за пополнение",
                           "description": f"Реферал пополнил баланс на {base_value} монет. Ваша доля: {pct:g}% = {amount} монет.",
                           "kind": "deposit_share", "ts": now, "referral_uid": invited_uid}
            return d
        atomic_update(ref_uid, upd)
    except Exception:
        log.exception("TikToker deposit commission failed for %s", request_id)

def _default_user() -> dict:
    return {
        "balance": 0, "inventory": {}, "lastFree": 0, "lastUser": 0,
        "used_promos": {}, "paid_ids": {}, "refUsed": False,
        "referralCaseAvailable": False, "referralCaseClaimed": False,
        "pending_topup_promo": None,
        "invited_by": "", "referral_code": "", "ref_earnings": 0, "referral_events": {},
        "is_tiktoker": False, "tiktoker_referral_bonus_paid": {},
        "ref_pending_earnings": 0, "ref_last_withdrawal_at": 0,
        "ref_earnings_by_user": {},
        "deposit_total_value": 0, "processed_deposit_requests": {},
        "medals": {}, "medals_hidden": False,
        "stats": {
            "casesOpened": 0, "itemsSold": 0, "upgradeSuccess": 0, "upgradeFail": 0,
            "totalEarned": 0, "donationsTotal": 0, "starsSpent": 0, "uniqueCollected": [],
            "coinsLost": 0, "coinsReferralEarned": 0, "depositCount": 0,
        },
        "themes": {"dark": True}, "theme": "dark", "referrals": 0,
        "created_promos": {},
        "username": "", "first_name": "", "photo_url": "",
        "rocket_session": {}
    }

def _normalize(data: dict) -> dict:
    defaults = _default_user()
    for k, v in defaults.items():
        data.setdefault(k, v)
    for k, v in defaults["stats"].items():
        data["stats"].setdefault(k, v)
    return data

def get_user_data(uid: str, strict: bool = False) -> dict | None:
    if not FIREBASE_OK:
        return None if strict else _default_user()
    data = user_ref(uid).get()
    if data is None and strict:
        return None
    return _normalize(data or {})

def atomic_update(uid: str, updater):
    if not FIREBASE_OK:
        return False
    def tx(current):
        d = _normalize(current or {})
        result = updater(d)
        return result if result is not None else None
    try:
        user_ref(uid).transaction(tx)
        return True
    except Exception:
        log.exception("transaction error uid=%s", uid)
        return False

def verify_init_data(init_data: str) -> dict | None:
    if not init_data or not BOT_TOKEN:
        return None
    try:
        parsed = dict(parse_qsl(init_data, strict_parsing=False))
        received_hash = parsed.pop("hash", None)
        if not received_hash:
            return None
        auth_date = int(parsed.get("auth_date", 0) or 0)
        if not auth_date or (time.time() - auth_date) > INIT_DATA_MAX_AGE:
            return None
        dcs = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, received_hash):
            return None
        return json.loads(parsed.get("user", "{}"))
    except Exception:
        return None

async def current_user(request: Request, x_telegram_init_data: str = Header(None), x_bf_demo: str = Header(None)):
    user = verify_init_data(x_telegram_init_data or "")
    if not user:
        raise HTTPException(401, "invalid initData")
    demo = str(x_bf_demo or "").lower() in ("1", "true", "yes")
    if demo:
        try:
            enabled = bool((fbdb.reference("meta/config/demo_mode_enabled").get() or False) if FIREBASE_OK else False)
        except Exception:
            enabled = False
        if not enabled:
            raise HTTPException(403, "Демо-режим сейчас отключён администратором")
        blocked = ("/api/create-invoice-link", "/api/deposit/request", "/api/deposit/cancel",
                   "/api/withdraw/request", "/api/withdraw/exchange", "/api/withdraw/cancel",
                   "/api/referral/withdraw", "/api/referral/create_promo", "/api/claim_referral",
                   "/api/claim_promo", "/api/poll/vote")
        if request.url.path in blocked:
            raise HTTPException(403, "Это действие недоступно в демо-режиме")
    DEMO_MODE.set(demo)
    return user

async def require_admin(user=Depends(current_user)):
    if DEMO_MODE.get():
        raise HTTPException(403, "Выйдите из демо-режима для управления сайтом")
    if not is_admin(user):
        raise HTTPException(403, "admin only")
    return user

def weighted_pick(entries):
    if not entries: return None
    total = sum(e.get("weight", 1) for e in entries)
    r = random.random() * total
    for e in entries:
        r -= e.get("weight", 1)
        if r <= 0: return e
    return entries[-1]

def roll_drop(case_cfg: dict, items_dict: dict) -> dict:
    if case_cfg.get("coins") and random.random() * 100 < float(case_cfg.get("coinChance", 0)):
        picked = weighted_pick(case_cfg["coins"])
        return {"type": "coin", "amount": int(picked["amount"])}
    picked = weighted_pick(case_cfg.get("items", []))
    if not picked: 
        picked = {"id": "trios"}
    item_data = items_dict.get(picked["id"]) or items_dict.get("trios")
    return {"type": "item", "item": dict(item_data)}

def drop_value(drop: dict) -> int:
    if drop["type"] == "coin": return int(drop["amount"])
    return int(drop["item"]["price"])

def roll_with_event_luck(case_cfg: dict, luck_mult: float, items_dict: dict) -> dict:
    best = roll_drop(case_cfg, items_dict)
    extra = max(0.0, luck_mult - 1.0)
    integer_extra = int(extra)
    frac_extra = extra - integer_extra
    for _ in range(integer_extra):
        cand = roll_drop(case_cfg, items_dict)
        if drop_value(cand) > drop_value(best): best = cand
    if random.random() < frac_extra:
        cand = roll_drop(case_cfg, items_dict)
        if drop_value(cand) > drop_value(best): best = cand
    return best

def make_inv_item(item: dict) -> dict:
    uid = "u_%d_%s" % (int(time.time() * 1000), "".join(random.choices("abcdef0123456789", k=6)))
    return {**item, "uid": uid}

def push_drop(nick: str, item_id: str, item_name: str, item_img: str | None, price: int, method: str, user_id: str,
              case_id: str | None = None, case_name: str | None = None, case_img: str | None = None, upgrade_chance: float | None = None):
    """Publish a drop with its source details for live-feed tooltips and top-drop cards."""
    if DEMO_MODE.get():
        return False
    if not FIREBASE_OK:
        log.error("Live drop not saved: Firebase Admin is not initialized")
        return False
    try:
        now_ms = int(time.time() * 1000)
        normalized_method = "upgrade" if method == "upgrade" else "case"
        drop = {
            "nick": str(nick or "Player")[:64],
            "itemId": str(item_id or ""),
            "itemName": str(item_name or "Предмет"),
            "itemImg": str(item_img or ""),
            "price": int(price or 0),
            "method": normalized_method,
            "user_id": str(user_id),
            "ts": now_ms,
        }
        if normalized_method == "case":
            drop["case_id"] = str(case_id or "")
            drop["case_name"] = str(case_name or case_id or "Кейс")[:100]
            drop["case_img"] = str(case_img or "")[:1000]
        elif upgrade_chance is not None:
            drop["upgrade_chance"] = round(max(0.0, min(100.0, float(upgrade_chance))), 2)
        # push() generates a collision-safe key even when many users win in one millisecond.
        ref = fbdb.reference("drop_feed").push()
        ref.set(drop)
        log.info("Live drop saved: key=%s uid=%s item=%s method=%s", ref.key, user_id, item_id, method)
        return True
    except Exception:
        log.exception("Failed to publish live drop (uid=%s, item=%s)", user_id, item_id)
        return False


def get_user_top_drop(user_id: str) -> dict | None:
    """Return this player's most valuable recorded drop across all saved drop history."""
    if not FIREBASE_OK:
        return None
    try:
        raw = fbdb.reference("drop_feed").get() or {}
        values = raw.values() if isinstance(raw, dict) else []
        candidates = []
        for entry in values:
            if not isinstance(entry, dict) or str(entry.get("user_id") or "") != str(user_id):
                continue
            item_id = str(entry.get("itemId") or "")
            item_name = str(entry.get("itemName") or "")
            if not item_id or not item_name:
                continue
            try:
                price = int(entry.get("price", 0) or 0)
            except (TypeError, ValueError):
                price = 0
            candidates.append({
                "nick": str(entry.get("nick") or "Player"),
                "itemId": item_id,
                "itemName": item_name,
                "itemImg": str(entry.get("itemImg") or ""),
                "price": price,
                "method": "upgrade" if entry.get("method") == "upgrade" else "case",
                "case_id": str(entry.get("case_id") or ""),
                "case_name": str(entry.get("case_name") or ""),
                "case_img": str(entry.get("case_img") or ""),
                "upgrade_chance": entry.get("upgrade_chance"),
                "user_id": str(user_id),
                "ts": int(entry.get("ts", 0) or 0),
            })
        return max(candidates, key=lambda d: (d["price"], d["ts"])) if candidates else None
    except Exception:
        log.exception("Could not calculate all-time top drop for uid=%s", user_id)
        return None

def get_active_event() -> dict | None:
    if not FIREBASE_OK: return None
    try:
        ev = fbdb.reference("meta/event").get()
        if not ev: return None
        if int(ev.get("endsAt", 0) or 0) < int(time.time() * 1000): return None
        return ev
    except Exception: return None

def get_active_poll() -> dict | None:
    if not FIREBASE_OK: return None
    try:
        p = fbdb.reference("meta/poll").get()
        if not p: return None
        if p.get("endsAt") and int(p["endsAt"]) < int(time.time() * 1000): return None
        return p
    except Exception: return None

def get_referral_level(invited_count: int) -> dict:
    current = REFERRAL_LEVELS[0]
    for lvl in REFERRAL_LEVELS:
        if invited_count >= lvl["invited"]: current = lvl
        else: break
    return current

def apply_referral_earnings(loser_uid: str, coins_lost: int):
    if coins_lost <= 0 or not FIREBASE_OK: return
    try:
        loser_data = get_user_data(loser_uid)
        referrer_uid = str(loser_data.get("invited_by") or "")
        if not referrer_uid: return
        ref_data = get_user_data(referrer_uid, strict=True)
        if not ref_data: return
        lvl = get_referral_level(int(ref_data.get("referrals", 0)))
        pct = lvl["pct"]
        bonus = int(coins_lost * pct / 100)
        if bonus <= 0: return
        now_ms = int(time.time() * 1000)
        loser_name = str(loser_data.get("first_name") or loser_data.get("username") or f"Игрок #{loser_uid}")[:64]
        loser_username = str(loser_data.get("username") or "")[:40]
        def upd(d):
            d["ref_pending_earnings"] = int(d.get("ref_pending_earnings", 0) or 0) + bonus
            d["ref_earnings"] = int(d.get("ref_earnings", 0) or 0) + bonus
            d["stats"]["coinsReferralEarned"] = int(d["stats"].get("coinsReferralEarned", 0)) + bonus
            d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + bonus
            ledger = d.setdefault("ref_earnings_by_user", {})
            old_entry = ledger.get(str(loser_uid), {})
            if not isinstance(old_entry, dict): old_entry = {}
            ledger[str(loser_uid)] = {
                "uid": str(loser_uid),
                "name": loser_name,
                "username": loser_username,
                "earned": int(old_entry.get("earned", 0) or 0) + bonus,
                "last_earned_at": now_ms,
            }
            return d
        atomic_update(referrer_uid, upd)
    except Exception:
        log.exception("referral earnings error")


bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None
dp = Dispatcher()

async def download_telegram_photo(photo_url: str) -> BufferedInputFile:
    """Download a public image ourselves and upload its bytes to Telegram.

    This avoids Telegram's URL-fetching limitations with redirects and some image hosts.
    """
    url = str(photo_url or "").strip().replace("\\&", "&")
    if not url.startswith(("https://", "http://")):
        raise ValueError("Ссылка на фото должна начинаться с http:// или https://")

    timeout = aiohttp.ClientTimeout(total=25, connect=10)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; BrainrotsFunnyBot/1.0)"}
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        async with session.get(url, allow_redirects=True) as response:
            if response.status != 200:
                raise ValueError(f"Хост фото вернул HTTP {response.status}")
            content_type = (response.headers.get("Content-Type") or "").split(";", 1)[0].lower()
            if not content_type.startswith("image/"):
                raise ValueError(f"Ссылка вернула не изображение (Content-Type: {content_type or 'не указан'})")
            max_bytes = 10 * 1024 * 1024
            if response.content_length and response.content_length > max_bytes:
                raise ValueError("Фото больше 10 МБ — уменьши его и загрузи снова")
            chunks = []
            total_bytes = 0
            async for chunk in response.content.iter_chunked(64 * 1024):
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise ValueError("Фото больше 10 МБ — уменьши его и загрузи снова")
                chunks.append(chunk)
            data = b"".join(chunks)
            if not data:
                raise ValueError("По ссылке пришёл пустой файл")

    extension = {
        "image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png",
        "image/webp": "webp", "image/gif": "gif"
    }.get(content_type, "jpg")
    return BufferedInputFile(data, filename=f"telegram_photo.{extension}")

DEFAULT_BOT_WELCOME = (
    "🧠 <b>Добро пожаловать в Brainrots Funny!</b>\n\n"
    "🎁 Открывай кейсы и собирай коллекцию брейнротов.\n"
    "⚡ Улучшай предметы, участвуй в игре «Ракета» и получай бонусы.\n\n"
    "Нажми кнопку ниже, чтобы перейти в игру."
)

def get_bot_config() -> dict:
    if not FIREBASE_OK: return {"welcome_text": DEFAULT_BOT_WELCOME, "welcome_photo": "", "welcome_buttons": []}
    try:
        cfg = fbdb.reference("meta/bot_config").get() or {}
        return {"welcome_text": str(cfg.get("welcome_text") or DEFAULT_BOT_WELCOME),
                "welcome_photo": str(cfg.get("welcome_photo") or ""),
                "welcome_buttons": cfg.get("welcome_buttons") if isinstance(cfg.get("welcome_buttons"), list) else []}
    except Exception:
        log.exception("Could not load bot config")
        return {"welcome_text": DEFAULT_BOT_WELCOME, "welcome_photo": "", "welcome_buttons": []}

def build_bot_keyboard(buttons: list, webapp_url: str = ""):
    rows = []
    if webapp_url:
        rows.append([types.InlineKeyboardButton(text="🎮 Открыть игру", web_app=types.WebAppInfo(url=webapp_url))])
    for item in buttons[:20]:
        if not isinstance(item, dict): continue
        label = str(item.get("text") or "Открыть")[:48]
        url = str(item.get("url") or "").strip()
        kind = str(item.get("type") or "url")
        if not label or not url or not url.startswith(("https://", "http://")): continue
        try:
            if kind == "webapp":
                button = types.InlineKeyboardButton(text=label, web_app=types.WebAppInfo(url=url))
            else:
                button = types.InlineKeyboardButton(text=label, url=url)
            rows.append([button])
        except Exception: continue
    return types.InlineKeyboardMarkup(inline_keyboard=rows) if rows else None

@dp.message(CommandStart())
async def on_message(message: types.Message):
    if not message.text:
        return
    log.info("Telegram /start received: chat_id=%s user_id=%s", message.chat.id, message.from_user.id if message.from_user else "unknown")
    try:
        await message.bot.send_chat_action(message.chat.id, action="typing")
    except Exception:
        pass

    base = WEBHOOK_URL or RENDER_URL or "https://example.com"
    parts = message.text.split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""
    cfg = get_bot_config()
    greeting = cfg["welcome_text"]
    if payload.startswith("ref_"):
        greeting += "\n\n🎟️ Ты перешёл по реферальной ссылке — бонусный кейс появится в игре после запуска."
    keyboard = build_bot_keyboard(cfg.get("welcome_buttons", []), base)
    photo = cfg.get("welcome_photo", "").strip()

    if photo:
        try:
            photo_file = await download_telegram_photo(photo)
            if len(greeting) <= 1024:
                await message.answer_photo(photo=photo_file, caption=greeting, parse_mode="HTML", reply_markup=keyboard)
            else:
                await message.answer_photo(photo=photo_file)
                await message.answer(greeting[:4096], parse_mode="HTML", reply_markup=keyboard)
            return
        except Exception:
            log.exception("Welcome photo failed; sending text instead (photo_url=%s)", photo[:180])

    try:
        await message.answer(greeting[:4096], parse_mode="HTML", reply_markup=keyboard)
    except Exception:
        log.exception("Telegram /start reply failed; retrying without formatting/buttons")
        await message.answer(greeting[:4096])

async def send_request_notice(uid: str, request_type: str, scheduled_at: int, changed: bool = False):
    if not bot or not uid or not scheduled_at: return
    try:
        dt = datetime.fromtimestamp(scheduled_at / 1000, ZoneInfo("Europe/Kyiv")).strftime("%d.%m.%Y в %H:%M")
        label = "вывод" if request_type == "withdrawal" else "пополнение"
        prefix = "🔄 <b>Расписание обновлено</b>\n\n" if changed else "📅 <b>Заявка запланирована</b>\n\n"
        action = ("зайди в игру и ожидай, пока администратор примет твой брейнрот на вывод" if request_type == "withdrawal" else "зайди в игру и будь готов принять брейнрота от администратора")
        text = (prefix + f"Твоё {label} назначено на <b>{dt} (Киев)</b>.\n\n"
                "Я напомню за 30 и 10 минут. Когда наступит время, " + action + ". Обычно передача занимает 10–20 минут.\n\n"
                "Если время изменится, бот сообщит об этом отдельно.")
        kb = build_bot_keyboard([], WEBHOOK_URL or RENDER_URL or "")
        await bot.send_message(int(uid), text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        log.exception("Could not send schedule notice to uid=%s", uid)

async def schedule_reminder_loop():
    """Send each scheduled-request reminder once; Firebase stores sent flags for restart safety."""
    while True:
        try:
            if bot and FIREBASE_OK:
                now = int(time.time() * 1000)
                for node, kind in (("withdraw_requests", "withdrawal"), ("deposit_requests", "deposit")):
                    all_requests = fbdb.reference(node).get() or {}
                    for rid, req in all_requests.items():
                        if not isinstance(req, dict) or req.get("status") != "scheduled": continue
                        due = int(req.get("scheduled_at", 0) or 0)
                        uid = str(req.get("user_uid") or "")
                        if not due or not uid: continue
                        for minutes, key in ((30, "reminder_30_sent"), (10, "reminder_10_sent"), (0, "reminder_due_sent")):
                            target = due - minutes * 60 * 1000
                            remaining = due - now
                            # Если сервис был перезапущен, не отправляем все три напоминания разом.
                            if req.get(key): continue
                            should_send = (minutes == 0 and remaining <= 0) or (minutes == 10 and 0 < remaining <= 10 * 60 * 1000) or (minutes == 30 and 10 * 60 * 1000 < remaining <= 30 * 60 * 1000)
                            if not should_send:
                                if remaining <= 0 or (minutes == 30 and remaining <= 10 * 60 * 1000):
                                    fbdb.reference(f"{node}/{rid}/{key}").set(True)
                                continue
                            if minutes == 0:
                                title = "⏰ <b>Время твоей заявки!</b>"
                                body = ("Зайди в игру сейчас и ожидай, пока администратор примет твой брейнрот на вывод. Обычно это занимает 10–20 минут." if kind == "withdrawal" else "Зайди в игру сейчас и будь готов принять брейнрота от администратора. Обычно передача занимает 10–20 минут.")
                            else:
                                title = f"🔔 <b>Напоминание: осталось {minutes} минут</b>"
                                body = ("Скоро время вывода. Подготовься зайти в игру и передать брейнрота." if kind == "withdrawal" else "Скоро время пополнения. Подготовься зайти в игру и принять брейнрота.")
                            label = "вывод" if kind == "withdrawal" else "пополнение"
                            try:
                                await bot.send_message(int(uid), f"{title}\n\nЗаявка на {label}.\n{body}", parse_mode="HTML",
                                                       reply_markup=build_bot_keyboard([], WEBHOOK_URL or RENDER_URL or ""))
                                fbdb.reference(f"{node}/{rid}/{key}").set(True)
                                if minutes == 10: fbdb.reference(f"{node}/{rid}/reminder_30_sent").set(True)
                                if minutes == 0:
                                    fbdb.reference(f"{node}/{rid}/reminder_30_sent").set(True)
                                    fbdb.reference(f"{node}/{rid}/reminder_10_sent").set(True)
                            except Exception:
                                log.exception("Reminder failed rid=%s", rid)
            await asyncio.sleep(20)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Schedule reminder loop error")
            await asyncio.sleep(20)

def validate_topup_promo(code: str, uid: str) -> dict | None:
    """Validate a top-up promo without consuming it. Consumption happens only after payment."""
    code = str(code or "").strip().upper()
    if not code:
        return None
    if not FIREBASE_OK:
        raise ValueError("База данных временно недоступна")
    promo = fbdb.reference(f"promos/{code}").get()
    if not isinstance(promo, dict):
        raise ValueError("Промокод не найден")
    if promo.get("type") != "topup":
        raise ValueError("Этот код не является промокодом на пополнение")
    now_ms = int(time.time() * 1000)
    expires_at = int(promo.get("expiresAt", 0) or 0)
    if expires_at and expires_at <= now_ms:
        raise ValueError("Срок действия промокода истёк")
    reward = int(promo.get("reward", 0) or 0)
    if not 1 <= reward <= 1000:
        raise ValueError("Некорректный бонус промокода")
    max_uses = int(promo.get("max_uses", 0) or 0)
    used = int(promo.get("used", 0) or 0)
    if max_uses > 0 and used >= max_uses:
        raise ValueError("Лимит активаций промокода исчерпан")
    if (promo.get("claimed_users") or {}).get(uid):
        raise ValueError("Вы уже использовали этот промокод")
    user_data = get_user_data(uid) or _default_user()
    if code in (user_data.get("used_promos") or {}):
        raise ValueError("Вы уже использовали этот промокод")
    return {"code": code, "reward": reward}

@dp.pre_checkout_query()
async def pre_checkout(q: types.PreCheckoutQuery):
    try:
        payload = json.loads(q.invoice_payload)
        pack = STARS_PACKAGES.get(payload.get("package_id"))
        if not pack:
            await q.answer(ok=False, error_message="Неизвестный пакет")
            return
        code = str(payload.get("promo_code") or "").strip().upper()
        if code:
            promo = validate_topup_promo(code, str(q.from_user.id))
            if not promo or int(payload.get("promo_reward", 0) or 0) != promo["reward"]:
                await q.answer(ok=False, error_message="Промокод больше недоступен")
                return
        await q.answer(ok=True)
    except ValueError as e:
        await q.answer(ok=False, error_message=str(e)[:180])
    except Exception:
        log.exception("Pre-checkout validation failed")
        await q.answer(ok=False, error_message="Не удалось проверить оплату. Попробуйте ещё раз.")

@dp.message(lambda m: m.successful_payment)
async def on_paid(message: types.Message):
    sp = message.successful_payment
    try:
        payload = json.loads(sp.invoice_payload)
    except Exception:
        log.exception("Invalid successful payment payload")
        return
    pack = STARS_PACKAGES.get(payload.get("package_id"))
    if not pack:
        log.error("Successful payment has unknown package: %r", payload)
        return
    uid = str(message.from_user.id)
    charge_id = sp.telegram_payment_charge_id or sp.provider_payment_charge_id
    if not charge_id:
        log.error("Successful payment without charge id for uid=%s", uid)
        return

    # Ignore duplicate Telegram payment updates before touching promo usage.
    existing = get_user_data(uid) or _default_user()
    if charge_id in (existing.get("paid_ids") or {}):
        return

    promo_code = str(payload.get("promo_code") or "").strip().upper()
    promo_reward = 0
    promo_claimed = False
    promo_ref = None
    if promo_code:
        try:
            promo_ref = fbdb.reference(f"promos/{promo_code}")
            before = promo_ref.get() or {}
            before_claimed = bool((before.get("claimed_users") or {}).get(uid))
            now_ms = int(time.time() * 1000)
            def tx_claim(current):
                if not isinstance(current, dict) or current.get("type") != "topup":
                    return None
                exp = int(current.get("expiresAt", 0) or 0)
                if exp and exp <= now_ms:
                    return None
                claimed = current.setdefault("claimed_users", {})
                if claimed.get(uid):
                    return None
                max_uses = int(current.get("max_uses", 0) or 0)
                used = int(current.get("used", 0) or 0)
                if max_uses > 0 and used >= max_uses:
                    return None
                reward = int(current.get("reward", 0) or 0)
                if reward != int(payload.get("promo_reward", 0) or 0) or not 1 <= reward <= 1000:
                    return None
                claimed[uid] = {"charge_id": str(charge_id), "claimedAt": now_ms}
                current["used"] = used + 1
                return current
            promo_ref.transaction(tx_claim)
            after = promo_ref.get() or {}
            claim_record = (after.get("claimed_users") or {}).get(uid)
            if (not before_claimed and isinstance(claim_record, dict)
                    and str(claim_record.get("charge_id")) == str(charge_id)):
                promo_claimed = True
                promo_reward = int(after.get("reward", 0) or 0)
            else:
                log.warning("Top-up promo %s could not be applied to paid invoice uid=%s", promo_code, uid)
        except Exception:
            log.exception("Could not redeem top-up promo %s for uid=%s", promo_code, uid)

    bonus_coins = int(int(pack["coins"]) * promo_reward / 100) if promo_claimed else 0
    total_coins = int(pack["coins"]) + bonus_coins
    applied = {"ok": False}
    def upd(d):
        applied["ok"] = False
        paid = d.setdefault("paid_ids", {})
        if charge_id in paid:
            return None
        paid[charge_id] = int(time.time() * 1000)
        if promo_claimed and promo_code:
            d.setdefault("used_promos", {})[promo_code] = True
        d["balance"] = int(d.get("balance", 0)) + total_coins
        d["stats"]["donationsTotal"] = int(d["stats"].get("donationsTotal", 0)) + 1
        d["stats"]["starsSpent"] = int(d["stats"].get("starsSpent", 0)) + pack["stars"]
        d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + total_coins
        d["last_topup_promo_bonus"] = bonus_coins
        applied["ok"] = True
        return d
    if not atomic_update(uid, upd) or not applied["ok"]:
        if promo_claimed and promo_ref is not None:
            def rollback(current):
                if not isinstance(current, dict): return current
                claim = (current.get("claimed_users") or {}).get(uid)
                if isinstance(claim, dict) and str(claim.get("charge_id")) == str(charge_id):
                    current["claimed_users"].pop(uid, None)
                    current["used"] = max(0, int(current.get("used", 0)) - 1)
                return current
            try: promo_ref.transaction(rollback)
            except Exception: log.exception("Failed to rollback promo claim after payment update error")
        log.error("Could not credit successful Stars payment uid=%s charge=%s", uid, charge_id)
        return

    apply_tiktoker_deposit_commission(uid, total_coins, str(charge_id))
    log_user_activity(uid, "stars_topup", {"stars": int(pack["stars"]), "coins": total_coins, "bonus": bonus_coins})
    msg = f"⭐ <b>Оплата прошла!</b>\n+{pack['coins']} монет начислено."
    if bonus_coins:
        msg += f"\n🎁 Промокод {promo_code}: +{bonus_coins} монет ({promo_reward}%)."
    elif promo_code:
        msg += "\n⚠️ Оплата зачислена, но промокод уже закончился или был использован."
    await message.answer(msg)

@asynccontextmanager
async def lifespan(app: FastAPI):
    polling_task = None
    reminder_task = None
    if bot:
        # Render runs one web process for this service. Long polling is more reliable here
        # than a webhook whose URL/proxy configuration can silently stop delivering updates.
        try:
            await bot.delete_webhook(drop_pending_updates=False)
            polling_task = asyncio.create_task(
                dp.start_polling(bot, handle_signals=False, allowed_updates=dp.resolve_used_update_types())
            )
            log.info("Telegram long polling started; webhook disabled; allowed_updates=%s", dp.resolve_used_update_types())
        except Exception:
            log.exception("Could not start Telegram long polling")
        reminder_task = asyncio.create_task(schedule_reminder_loop())
    else:
        log.error("BOT_TOKEN is missing: Telegram bot is disabled")
    yield
    for task in (reminder_task, polling_task):
        if task:
            task.cancel()
            try: await task
            except asyncio.CancelledError: pass
            except Exception: log.exception("Background task shutdown error")
    if bot:
        try:
            await bot.delete_webhook(drop_pending_updates=False)
            await bot.session.close()
        except Exception: log.exception("Telegram shutdown error")

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["*"], allow_headers=["*"])

BASE = Path(__file__).parent
if (BASE / "assets").exists():
    app.mount("/assets", StaticFiles(directory=BASE / "assets"), name="assets")

@app.get("/", response_class=HTMLResponse)
async def root():
    idx = BASE / "index.html"
    if not idx.exists(): return HTMLResponse("<h1>no index</h1>", status_code=404)
    return HTMLResponse(idx.read_text(encoding="utf-8"))

@app.get("/health")
async def health():
    return {"ok": True, "firebase_ok": FIREBASE_OK}

@app.get("/api/items")
async def api_items():
    return {"items": list(get_items_dict().values())}

@app.get("/api/drops/recent")
async def api_recent_drops():
    """Read recent drops using the same Firebase Admin database as drop writers."""
    if not FIREBASE_OK:
        return {"drops": [], "firebase_ok": False, "error": "Firebase Admin is not initialized"}
    try:
        raw = fbdb.reference("drop_feed").get() or {}
        values = list(raw.values()) if isinstance(raw, dict) else []
        clean = []
        for drop in values:
            if not isinstance(drop, dict):
                continue
            item_id = str(drop.get("itemId") or "").strip()
            item_name = str(drop.get("itemName") or "").strip()
            if not item_id or not item_name:
                continue
            clean.append({
                "nick": str(drop.get("nick") or "Player"),
                "itemId": item_id, "itemName": item_name,
                "itemImg": str(drop.get("itemImg") or ""),
                "price": int(drop.get("price", 0) or 0),
                "method": "upgrade" if drop.get("method") == "upgrade" else "case",
                "case_id": str(drop.get("case_id") or ""),
                "case_name": str(drop.get("case_name") or ""),
                "case_img": str(drop.get("case_img") or ""),
                "upgrade_chance": drop.get("upgrade_chance"),
                "user_id": str(drop.get("user_id") or ""),
                "ts": int(drop.get("ts", 0) or 0),
            })
        clean.sort(key=lambda d: d["ts"], reverse=True)
        return {"drops": clean[:200], "firebase_ok": True, "count": len(clean)}
    except Exception as e:
        log.exception("Could not read recent drops")
        return {"drops": [], "firebase_ok": False, "error": str(e)[:180]}

@app.post("/api/presence/heartbeat")
async def api_presence_heartbeat(user=Depends(current_user)):
    if not FIREBASE_OK:
        raise HTTPException(503, "Firebase сейчас недоступен")
    uid = str(user["id"])
    now_ms = int(time.time() * 1000)
    first_name = str(user.get("first_name") or "Игрок")[:40]
    username = str(user.get("username") or "")[:40]
    try:
        fbdb.reference(f"presence/{uid}").set({
            "uid": uid,
            "name": first_name,
            "username": username,
            "last_seen": now_ms,
        })
    except Exception:
        log.exception("Presence heartbeat failed for %s", uid)
        raise HTTPException(503, "Не удалось обновить онлайн-статус")
    return {"ok": True, "last_seen": now_ms}

@app.get("/api/presence/online")
async def api_presence_online(user=Depends(current_user)):
    if not FIREBASE_OK:
        return {"online": [], "count": 0, "firebase_ok": False}
    now_ms = int(time.time() * 1000)
    cutoff = now_ms - 75_000
    try:
        raw = fbdb.reference("presence").get() or {}
        online = []
        stale = []
        if isinstance(raw, dict):
            for uid, entry in raw.items():
                if not isinstance(entry, dict):
                    continue
                try:
                    last_seen = int(entry.get("last_seen", 0) or 0)
                except (TypeError, ValueError):
                    last_seen = 0
                if last_seen >= cutoff:
                    online.append({
                        "uid": str(uid),
                        "name": str(entry.get("name") or "Игрок")[:40],
                        "username": str(entry.get("username") or "")[:40],
                        "last_seen": last_seen,
                    })
                else:
                    stale.append(str(uid))
        for stale_uid in stale[:100]:
            try:
                fbdb.reference(f"presence/{stale_uid}").delete()
            except Exception:
                pass
        online.sort(key=lambda player: player["last_seen"], reverse=True)
        return {"online": online[:50], "count": len(online), "firebase_ok": True}
    except Exception:
        log.exception("Could not read online presence")
        return {"online": [], "count": 0, "firebase_ok": False}

@app.get("/api/cases")
async def api_cases():
    cases = get_cases_dict()
    sections = get_sections_list()
    return {"cases": list(cases.values()), "sections": sections}

@app.get("/api/config")
async def api_public_config():
    try:
        cfg = fbdb.reference("meta/config").get() or {} if FIREBASE_OK else {}
    except Exception:
        cfg = {}
    maintenance = cfg.get("maintenance") if isinstance(cfg, dict) else {}
    return {
        "logo_url": str(cfg.get("logo_url") or "") if isinstance(cfg, dict) else "",
        "rocket_min_crash": (cfg.get("rocket_min_crash", 1.2) if isinstance(cfg, dict) else 1.2),
        "rocket_max_crash": (cfg.get("rocket_max_crash", 5.0) if isinstance(cfg, dict) else 5.0),
        "maintenance": maintenance if isinstance(maintenance, dict) else {},
        "demo_mode_enabled": bool(cfg.get("demo_mode_enabled", False)) if isinstance(cfg, dict) else False,
        "pc_banners": cfg.get("pc_banners", []) if isinstance(cfg, dict) and isinstance(cfg.get("pc_banners", []), list) else [],
    }

@app.post("/api/admin/config")
async def api_admin_config_save(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK:
        raise HTTPException(503, "Firebase сейчас недоступен")
    body = await request.json()
    cfg_ref = fbdb.reference("meta/config")
    current = cfg_ref.get() or {}
    if not isinstance(current, dict): current = {}
    for key in ("logo_url", "rocket_min_crash", "rocket_max_crash", "demo_mode_enabled"):
        if key in body: current[key] = bool(body[key]) if key == "demo_mode_enabled" else body[key]
    if "pc_banners" in body and isinstance(body.get("pc_banners"), list):
        clean_banners = []
        for raw_banner in body["pc_banners"][:20]:
            banner = str(raw_banner or "").strip()
            if banner.startswith(("https://", "http://")) and len(banner) <= 1000:
                clean_banners.append(banner)
            elif re.match(r"^data:image/(jpeg|png|webp);base64,", banner) and len(banner) <= 1100000:
                clean_banners.append(banner)
        current["pc_banners"] = clean_banners
    maintenance = body.get("maintenance")
    if isinstance(maintenance, dict):
        title = str(maintenance.get("title") or "Технический перерыв")[:100]
        description = str(maintenance.get("description") or "Мы скоро вернёмся.")[:500]
        footer = str(maintenance.get("footer") or "")[:200]
        enabled = bool(maintenance.get("enabled"))
        countdown_enabled = bool(maintenance.get("countdown_enabled"))
        minutes = max(1, min(10080, int(maintenance.get("minutes", 1) or 1))) if countdown_enabled else 0
        now_ms = int(time.time() * 1000)
        current["maintenance"] = {
            "enabled": enabled, "title": title, "description": description,
            "footer": footer, "countdown_enabled": countdown_enabled,
            "minutes": minutes,
            "until": now_ms + minutes * 60 * 1000 if enabled and countdown_enabled else 0,
            "updated_at": now_ms, "updated_by": str(user["id"]),
        }
    cfg_ref.set(current)
    return {"ok": True, "config": current}

@app.get("/api/me")
async def api_me(user=Depends(current_user)):
    uid = str(user["id"])
    data = get_user_data(uid)
    uname = (user.get("first_name", "") + user.get("last_name", "") + user.get("username", "")).lower()
    data["uid"] = uid
    data["top_drop_all_time"] = get_user_top_drop(uid)
    data["hasUserCase"] = BOT_USERNAME.lower() in uname
    data["referralCaseAvailable"] = bool(data.get("referralCaseAvailable", False))
    data["isAdmin"] = is_admin(user)
    try:
        maintenance = fbdb.reference("meta/config/maintenance").get() or {} if FIREBASE_OK else {}
    except Exception:
        maintenance = {}
    data["maintenance"] = maintenance if isinstance(maintenance, dict) else {}
    data["freeCooldownMs"] = FREE_COOLDOWN_MS
    data["userCooldownMs"] = USER_COOLDOWN_MS
    data["telegram_username"] = user.get("username", "")
    data["my_medals"] = get_user_medals(uid)
    lvl = get_referral_level(int(data.get("referrals", 0)))
    data["referral_level"] = lvl
    data["referral_pct"] = lvl["pct"]

    def save_un(d):
        d["username"] = user.get("username", "")
        d["first_name"] = user.get("first_name", "")
        d["photo_url"] = user.get("photo_url", "")
        return d
    atomic_update(uid, save_un)
    return data

@app.get("/api/event")
async def api_event():
    return {"event": get_active_event()}

@app.get("/api/poll")
async def api_poll(user=Depends(current_user)):
    p = get_active_poll()
    if not p: return {"poll": None}
    uid = str(user["id"])
    my_vote = p.get("voters", {}).get(uid)
    options = p.get("options", [])
    return {"poll": {"id": p.get("id"), "question": p.get("question"), "options": options,
                     "endsAt": p.get("endsAt"), "myVote": my_vote if my_vote is not None else None,
                     "totalVotes": sum(int(o.get("votes", 0)) for o in options)}}

@app.post("/api/poll/vote")
async def api_poll_vote(request: Request, user=Depends(current_user)):
    body = await request.json()
    try: option_index = int(body.get("option_index", -1))
    except: raise HTTPException(400, "bad option")
    if not FIREBASE_OK: raise HTTPException(503, "Database unavailable")
    uid = str(user["id"])
    ref = fbdb.reference("meta/poll")
    result = {"ok": False, "reason": None}
    def tx(current):
        if not current: result["reason"] = "no poll"; return None
        if current.get("endsAt") and int(current["endsAt"]) < int(time.time() * 1000):
            result["reason"] = "poll ended"; return None
        opts = current.get("options", [])
        if option_index < 0 or option_index >= len(opts):
            result["reason"] = "bad option"; return None
        voters = current.setdefault("voters", {})
        if uid in voters: result["reason"] = "already voted"; return None
        voters[uid] = option_index
        opts[option_index]["votes"] = int(opts[option_index].get("votes", 0)) + 1
        result["ok"] = True
        return current
    try: ref.transaction(tx)
    except: raise HTTPException(500, "transaction failed")
    if not result["ok"]: raise HTTPException(400, result["reason"] or "failed")
    return {"ok": True}

async def is_subscribed_to_channel(uid: str) -> bool:
    if not bot:
        raise HTTPException(503, "Проверка подписки временно недоступна")
    try:
        member = await bot.get_chat_member(chat_id="@BrainrotFunOfficial", user_id=int(uid))
        status = getattr(member, "status", "")
        status = getattr(status, "value", status)
        return status in ("creator", "administrator", "member") or (status == "restricted" and bool(getattr(member, "is_member", False)))
    except Exception as exc:
        log.warning("Subscription check failed for %s: %s", uid, exc)
        raise HTTPException(503, "Не удалось проверить подписку. Откройте бота и попробуйте ещё раз")

@app.get("/api/subscription/check")
async def api_subscription_check(user=Depends(current_user)):
    subscribed = await is_subscribed_to_channel(str(user["id"]))
    return {"subscribed": subscribed, "channel": "@BrainrotFunOfficial"}

@app.post("/api/open_case")
async def api_open_case(request: Request, user=Depends(current_user)):
    body = await request.json()
    case_type = body.get("case_type", "")
    multiplier = int(body.get("multiplier", 1))
    cases = get_cases_dict()
    if case_type not in cases: raise HTTPException(400, "Неизвестный кейс")
    if multiplier < 1 or multiplier > MAX_MULTIPLIER: raise HTTPException(400, "Неверный множитель")
    if case_type in ("free", "user", "referral"): multiplier = 1

    case_cfg = cases[case_type]
    uid = str(user["id"])
    nick = user.get("first_name") or "Player"
    now = int(time.time() * 1000)
    data = get_user_data(uid)

    if case_type == "free":
        if now - int(data.get("lastFree", 0)) < FREE_COOLDOWN_MS:
            raise HTTPException(400, "Бесплатный кейс ещё не готов")
        if not await is_subscribed_to_channel(uid):
            raise HTTPException(403, "Подпишитесь на @BrainrotFunOfficial и проверьте подписку")
        price = 0
    elif case_type == "referral":
        if not data.get("referralCaseAvailable"):
            raise HTTPException(403, "Реферальный кейс доступен только один раз по реферальной ссылке")
        price = 0
    elif case_type == "user":
        uname = (user.get("first_name", "") + user.get("last_name", "") + user.get("username", "")).lower()
        if BOT_USERNAME.lower() not in uname:
            raise HTTPException(400, "Вы не указали бота в нике!")
        if now - int(data.get("lastUser", 0)) < USER_COOLDOWN_MS:
            raise HTTPException(400, "Кейс за Юз ещё не готов")
        price = 0
    else:
        price = int(case_cfg.get("price", 0)) * multiplier

    if int(data.get("balance", 0)) < price: raise HTTPException(400, "Недостаточно монет")

    event = get_active_event()
    luck_mult = float(event["multiplier"]) if event else 1.0
    items_dict = get_items_dict()

    results = [roll_with_event_luck(case_cfg, luck_mult, items_dict) for _ in range(multiplier)]

    def upd(d):
        if price > 0:
            if int(d.get("balance", 0)) < price: return None
        if case_type == "free": d["lastFree"] = now
        elif case_type == "user": d["lastUser"] = now
        elif case_type == "referral":
            if not d.get("referralCaseAvailable"): return None
            d["referralCaseAvailable"] = False
            d["referralCaseOpenedAt"] = now
        else: d["balance"] = int(d.get("balance", 0)) - price

        inv = d.setdefault("inventory", {})
        coins_won = 0
        for r in results:
            if r["type"] == "coin":
                coins_won += r["amount"]
            else:
                new_item = make_inv_item(r["item"])
                inv[new_item["uid"]] = new_item
                uniq = set(d["stats"].get("uniqueCollected", []))
                uniq.add(r["item"]["id"])
                d["stats"]["uniqueCollected"] = list(uniq)

        d["balance"] = int(d.get("balance", 0)) + coins_won
        d["stats"]["casesOpened"] = int(d["stats"].get("casesOpened", 0)) + multiplier
        d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + coins_won
        return d

    if not atomic_update(uid, upd): raise HTTPException(400, "Не удалось открыть кейс.")
    for r in results:
        if r["type"] != "coin":
            push_drop(nick, r["item"]["id"], r["item"]["name"], r["item"]["img"], r["item"]["price"],
                      "case", uid, case_id=case_type, case_name=case_cfg.get("name", case_type), case_img=case_cfg.get("img", ""))
    if price > 0 and case_cfg.get("tiktoker_share_enabled") and case_cfg.get("tiktoker_uid") and not DEMO_MODE.get():
        creator_uid = str(case_cfg.get("tiktoker_uid"))
        creator = get_user_data(creator_uid, strict=True) or {}
        creator_pct = max(0.0, min(100.0, float(case_cfg.get("tiktoker_share_pct", 0) or 0)))
        creator_amount = int(price * creator_pct / 100)
        if creator.get("is_tiktoker") and creator_amount > 0:
            unit_price = int(case_cfg.get("price", 0) or 0)
            add_referral_event(creator_uid, creator_amount,
                f"Доход с кейса: {case_cfg.get('name', case_type)}",
                f"Игрок {nick} открыл кейс «{case_cfg.get('name', case_type)}» ×{multiplier}. Вам начислено {creator_pct:g}% от стоимости открытий ({unit_price} × {multiplier} = {price} монет) = {creator_amount} монет.",
                "case_share")
    log_user_activity(uid, "case_open", {"case_id": case_type, "case_name": case_cfg.get("name", case_type),
                                          "price": price, "multiplier": multiplier,
                                          "results": [{"type": r.get("type"), "name": r.get("item", {}).get("name") if r.get("type") == "item" else "Монеты",
                                                       "item_id": r.get("item", {}).get("id") if r.get("type") == "item" else "",
                                                       "img": r.get("item", {}).get("img") if r.get("type") == "item" else "",
                                                       "amount": r.get("amount") if r.get("type") == "coin" else r.get("item", {}).get("price")} for r in results]})
    new_data = get_user_data(uid)
    return {"ok": True, "results": results, "balance": new_data["balance"],
            "inventory": new_data["inventory"], "lastFree": new_data.get("lastFree", 0),
            "lastUser": new_data.get("lastUser", 0), "eventBoost": luck_mult}

@app.post("/api/sell_item")
async def api_sell_item(request: Request, user=Depends(current_user)):
    body = await request.json()
    item_uid = body.get("uid", "")
    if not item_uid: raise HTTPException(400, "Не указан предмет")
    uid = str(user["id"])
    before_item = (get_user_data(uid).get("inventory", {}) or {}).get(item_uid, {})
    items_dict = get_items_dict()
    def upd(d):
        inv = d.get("inventory", {})
        if item_uid not in inv: return None
        if inv[item_uid].get("withdraw_request"):
            raise HTTPException(400, "Предмет зарезервирован в заявке на вывод")
        item = inv.pop(item_uid)
        live_price = int(item.get("price") if item.get("mutation_id") else items_dict.get(item.get("id"), {}).get("price", item.get("price", 0)))
        d["balance"] = int(d.get("balance", 0)) + live_price
        d["stats"]["itemsSold"] = int(d["stats"].get("itemsSold", 0)) + 1
        return d
    if not atomic_update(uid, upd): raise HTTPException(400, "Ошибка продажи")
    data = get_user_data(uid)
    log_user_activity(uid, "sell_item", {"uid": item_uid, "name": before_item.get("name", before_item.get("id", "Предмет")),
                                           "price": int(before_item.get("price", 0) or 0)})
    return {"ok": True, "balance": data["balance"], "inventory": data["inventory"]}

@app.post("/api/sell_all")
async def api_sell_all(request: Request, user=Depends(current_user)):
    uid = str(user["id"])
    items_dict = get_items_dict()
    summary = {"total": 0, "count": 0}
    def upd(d):
        inv = d.get("inventory", {})
        sellable = {k:v for k,v in inv.items() if not v.get("withdraw_request")}
        if not sellable: return None
        total = sum(int(i.get("price") if i.get("mutation_id") else items_dict.get(i.get("id"), {}).get("price", i.get("price", 0))) for i in sellable.values())
        count = len(sellable)
        summary.update({"total": total, "count": count})
        for k in sellable: del inv[k]
        d["balance"] = int(d.get("balance", 0)) + total
        d["stats"]["itemsSold"] = int(d["stats"].get("itemsSold", 0)) + count
        return d
    if not atomic_update(uid, upd): raise HTTPException(400, "Нечего продавать")
    data = get_user_data(uid)
    log_user_activity(uid, "sell_all", summary)
    return {"ok": True, "balance": data["balance"], "inventory": data["inventory"]}

@app.post("/api/shop/buy")
async def api_shop_buy(request: Request, user=Depends(current_user)):
    body = await request.json()
    item_id = str(body.get("item_id", ""))
    items_dict = get_items_dict()
    item = items_dict.get(item_id)
    if not item: raise HTTPException(404, "Предмет не найден")
    
    cost = int(item["price"] * 1.5)
    uid = str(user["id"])
    
    def upd(d):
        if int(d.get("balance", 0)) < cost: return None
        d["balance"] = int(d.get("balance", 0)) - cost
        new_item = make_inv_item(item)
        new_item["bought"] = True
        d.setdefault("inventory", {})[new_item["uid"]] = new_item
        return d
        
    if not atomic_update(uid, upd): raise HTTPException(400, "Недостаточно монет")
    data = get_user_data(uid)
    return {"ok": True, "balance": data["balance"], "inventory": data["inventory"]}

@app.post("/api/upgrade")
async def api_upgrade(request: Request, user=Depends(current_user)):
    body = await request.json()
    input_uids = body.get("input_uids", [])
    target_id = body.get("target_id", "")
    if not isinstance(input_uids, list) or not (1 <= len(input_uids) <= MAX_UPG_INPUTS):
        raise HTTPException(400, f"Выберите от 1 до {MAX_UPG_INPUTS} предметов")
    if len(set(input_uids)) != len(input_uids): raise HTTPException(400, "Дубликаты предметов")
    items_dict = get_items_dict()
    mutation_id = ""
    base_target_id = str(target_id)
    if "::" in base_target_id:
        base_target_id, mutation_id = base_target_id.split("::", 1)
    target = dict(items_dict.get(base_target_id) or {})
    if not target: raise HTTPException(400, "Неизвестная цель")
    if mutation_id:
        mutation = next((m for m in target.get("mutations", []) if str(m.get("id")) == mutation_id), None)
        if not mutation: raise HTTPException(400, "Эта мутация не назначена брейнроту")
        target["base_id"] = base_target_id
        target["target_key"] = str(target_id)
        target["id"] = base_target_id
        target["mutation_id"] = mutation_id
        target["mutation_name"] = str(mutation.get("name", "Мутация"))
        target["mutation_icon"] = str(mutation.get("mutation_icon") or EVENT_TYPES.get(str(mutation.get("mutation_type_id", "")), {}).get("img", ""))
        target["mutation_color"] = str(mutation.get("mutation_color") or EVENT_TYPES.get(str(mutation.get("mutation_type_id", "")), {}).get("color", ""))
        target["name"] = f"{target['name']} · {target['mutation_name']}"
        target["img"] = str(mutation.get("img") or target.get("img", ""))
        target["price"] = max(1, int(mutation.get("price") or round(int(target.get("price", 1)) * float(mutation.get("price_multiplier", 1.0)))))
        target["rarity"] = mutation.get("rarity") or target.get("rarity", "common")
    uid = str(user["id"])
    data = get_user_data(uid)
    inv = data.get("inventory", {})
    total = 0
    for iuid in input_uids:
        if iuid not in inv: raise HTTPException(400, "Предмет не найден в инвентаре")
        if inv[iuid].get("withdraw_request"): raise HTTPException(400, "Предмет находится в заявке на вывод")
        total += int(inv[iuid].get("price") if inv[iuid].get("mutation_id") else items_dict.get(inv[iuid].get("id"), {}).get("price", inv[iuid].get("price", 0)))
    if total <= 0: raise HTTPException(400, "Сумма предметов некорректна")
    if int(target["price"]) <= total: raise HTTPException(400, "Цель должна стоить больше суммы")
    chance = min(MAX_UPGRADE_CHANCE, (total / int(target["price"])) * 100)
    success = random.random() * 100 <= chance
    def upd(d):
        inv2 = d.get("inventory", {})
        for iuid in input_uids:
            if iuid not in inv2: return None
        for iuid in input_uids: del inv2[iuid]
        if success:
            new_item = make_inv_item(target)
            inv2[new_item["uid"]] = new_item
            d["stats"]["upgradeSuccess"] = int(d["stats"].get("upgradeSuccess", 0)) + 1
            uniq = set(d["stats"].get("uniqueCollected", []))
            uniq.add(target["id"])
            d["stats"]["uniqueCollected"] = list(uniq)
        else:
            d["stats"]["upgradeFail"] = int(d["stats"].get("upgradeFail", 0)) + 1
            d["stats"]["coinsLost"] = int(d["stats"].get("coinsLost", 0)) + total
        return d
    if not atomic_update(uid, upd): raise HTTPException(400, "Ошибка апгрейда")
    if success:
        push_drop(user.get("first_name") or "Player", target["id"], target["name"], target["img"],
                  target["price"], "upgrade", uid, upgrade_chance=chance)
    else:
        apply_referral_earnings(uid, total)
    log_user_activity(uid, "upgrade", {"success": success, "chance": round(chance, 2), "input_value": total,
                                        "input_items": [{"name": inv[iuid].get("name", inv[iuid].get("id", "Предмет")),
                                                         "price": int(inv[iuid].get("price", 0) or 0)} for iuid in input_uids if iuid in inv],
                                        "target": target.get("name"), "target_id": target.get("id"),
                                        "target_img": target.get("img"), "target_price": target.get("price")})
    new_data = get_user_data(uid)
    return {"ok": True, "success": success, "chance": chance, "target": target,
            "balance": new_data["balance"], "inventory": new_data["inventory"]}

@app.post("/api/rocket/start")
async def api_rocket_start(request: Request, user=Depends(current_user)):
    body = await request.json()
    try:
        bet_coins = int(body.get("bet_coins", 0))
        delay_ms = max(0, min(30000, int(body.get("delay_ms", 0))))
    except Exception:
        raise HTTPException(400, "Некорректная ставка")
    bet_items = body.get("bet_items", [])
    if not isinstance(bet_items, list) or len(set(bet_items)) != len(bet_items):
        raise HTTPException(400, "Некорректный список предметов")
    if bet_coins < 0 or (bet_coins < 10 and not bet_items):
        raise HTTPException(400, "Минимальная ставка 10 монет или предметы")
    uid = str(user["id"])
    data = get_user_data(uid)
    inv = data.get("inventory", {}) or {}
    items_dict = get_items_dict()
    total_val = bet_coins
    for iuid in bet_items:
        if iuid not in inv: raise HTTPException(400, "Предмет не найден")
        if inv[iuid].get("bought"): raise HTTPException(400, "Купленные предметы нельзя ставить")
        if inv[iuid].get("withdraw_request"): raise HTTPException(400, "Предмет зарезервирован в заявке на вывод")
        total_val += int(inv[iuid].get("price") if inv[iuid].get("mutation_id") else items_dict.get(inv[iuid]["id"], {}).get("price", inv[iuid].get("price", 0)))
    if int(data.get("balance", 0)) < bet_coins:
        raise HTTPException(400, "Недостаточно монет")
    cfg = fbdb.reference("meta/config").get() or {} if FIREBASE_OK else {}
    min_crash = max(1.01, float(cfg.get("rocket_min_crash", 1.2) or 1.2))
    max_crash = max(min_crash, float(cfg.get("rocket_max_crash", 5.0) or 5.0))
    crash_at = random.uniform(min_crash, max_crash)
    start_time = int(time.time() * 1000) + delay_ms
    def upd(d):
        if d.get("rocket_session"):
            old = d.get("rocket_session") or {}
            old_crash_time = int(old.get("start_time", 0)) + int(max(0, (float(old.get("crash_at", 1.0)) - 1.0) / 0.15) * 1000)
            if int(time.time() * 1000) < old_crash_time:
                return None
        if int(d.get("balance", 0)) < bet_coins: return None
        d["balance"] = int(d.get("balance", 0)) - bet_coins
        inv2 = d.setdefault("inventory", {})
        for iuid in bet_items:
            if iuid not in inv2: return None
        for iuid in bet_items: del inv2[iuid]
        d["rocket_session"] = {
            "start_time": start_time, "bet_coins": bet_coins,
            "bet_items": bet_items, "crash_at": crash_at, "total_val": total_val,
        }
        return d
    if not atomic_update(uid, upd): raise HTTPException(400, "У вас уже идёт раунд или ставка изменилась")
    new_data = get_user_data(uid)
    return {"ok": True, "balance": new_data["balance"], "inventory": new_data["inventory"],
            "start_time": start_time, "crash_at": crash_at, "total_val": total_val}

@app.post("/api/rocket/cashout")
async def api_rocket_cashout(request: Request, user=Depends(current_user)):
    body = await request.json()
    target_ids = body.get("target_ids", [])
    if not isinstance(target_ids, list): raise HTTPException(400, "Некорректный список предметов")
    uid = str(user["id"])
    data = get_user_data(uid)
    sess = data.get("rocket_session") or {}
    if not sess: raise HTTPException(400, "Нет активной игры")
    now = int(time.time() * 1000)
    start_time = int(sess.get("start_time", 0))
    if now < start_time: raise HTTPException(400, "Ракета ещё не взлетела")
    elapsed = (now - start_time) / 1000.0
    server_mult = 1.0 + elapsed * 0.15
    crash_at = float(sess.get("crash_at", 1.0))
    if server_mult >= crash_at:
        def clear_lost(d):
            d["rocket_session"] = {}
            return d
        atomic_update(uid, clear_lost)
        raise HTTPException(400, "Ракета упала! Вы проиграли.")
    win_amount = int(int(sess.get("total_val", 0)) * server_mult)
    items_dict = get_items_dict()
    target_items = []
    target_total = 0
    for item_id in target_ids:
        target = items_dict.get(str(item_id))
        if not target: raise HTTPException(400, f"Предмет {item_id} не найден")
        target_items.append(target)
        target_total += int(target.get("price", 0))
    if target_total > win_amount:
        raise HTTPException(400, "Выбранные брейнроты дороже выигрыша")
    remainder = win_amount - target_total
    def upd(d):
        current = d.get("rocket_session") or {}
        if not current or int(current.get("start_time", 0)) != start_time:
            return None
        d["rocket_session"] = {}
        # Coin payout is the default. When the player chooses brainrots,
        # the hidden win value is converted into the selected items instead.
        if not target_items:
            d["balance"] = int(d.get("balance", 0)) + win_amount
            d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + win_amount
        inv2 = d.setdefault("inventory", {})
        for target in target_items:
            new_item = make_inv_item(target)
            inv2[new_item["uid"]] = new_item
        return d
    if not atomic_update(uid, upd): raise HTTPException(400, "Раунд уже завершён")
    new_data = get_user_data(uid)
    return {"ok": True, "multiplier": server_mult, "win_amount": win_amount,
            "remainder": (remainder if not target_items else 0), "discarded_value": (remainder if target_items else 0), "balance": new_data["balance"], "inventory": new_data["inventory"]}

@app.post("/api/rocket/crash")
async def api_rocket_crash(user=Depends(current_user)):
    uid = str(user["id"])
    data = get_user_data(uid)
    sess = data.get("rocket_session") or {}
    if not sess: return {"ok": True}
    now = int(time.time() * 1000)
    start_time = int(sess.get("start_time", 0))
    crash_at = float(sess.get("crash_at", 1.0))
    crash_time = start_time + int(max(0.0, crash_at - 1.0) / 0.15 * 1000)
    if now < crash_time:
        raise HTTPException(400, "Раунд ещё не завершился")
    def clear(d):
        current = d.get("rocket_session") or {}
        if int(current.get("start_time", 0)) != start_time: return None
        d["rocket_session"] = {}
        return d
    atomic_update(uid, clear)
    return {"ok": True}

@app.post("/api/claim_promo")
async def api_claim_promo(request: Request, user=Depends(current_user)):
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    if not code: raise HTTPException(400, "Введите код")
    if not FIREBASE_OK: raise HTTPException(503, "База данных недоступна")
    uid = str(user["id"])
    data = get_user_data(uid)
    if code in data.get("used_promos", {}): raise HTTPException(400, "Вы уже использовали этот промокод")
    promo_ref = fbdb.reference(f"promos/{code}")
    promo_data = promo_ref.get()
    if not promo_data: raise HTTPException(404, "Промокод не найден")
    expires_at = int(promo_data.get("expiresAt", 0) or 0)
    if expires_at and expires_at <= int(time.time() * 1000):
        raise HTTPException(400, "Срок действия промокода истёк")
    promo_type = promo_data.get("type", "coins")
    reward = int(promo_data.get("reward", 0) or 0)
    case_id = str(promo_data.get("case_id", "") or "")
    if promo_type not in ("coins", "case", "topup"):
        raise HTTPException(400, "Неизвестный тип промокода")
    if promo_type == "topup":
        raise HTTPException(400, "Промокод на пополнение вводится при выборе пакета монет за Telegram Stars")
    if promo_type == "case":
        cases = get_cases_dict()
        if case_id not in cases: raise HTTPException(400, "Кейс не найден")
        results = [roll_drop(cases[case_id], get_items_dict())]
    else:
        results = None

    transaction_result = {"ok": False}
    def tx_promo(current):
        if not isinstance(current, dict): return None
        cur_exp = int(current.get("expiresAt", 0) or 0)
        if cur_exp and cur_exp <= int(time.time() * 1000): return None
        claimed = current.setdefault("claimed_users", {})
        if claimed.get(uid): return None
        max_uses = int(current.get("max_uses", 0) or 0)
        used = int(current.get("used", 0) or 0)
        if max_uses > 0 and used >= max_uses: return None
        claimed[uid] = True
        current["used"] = used + 1
        transaction_result["ok"] = True
        return current
    try:
        promo_ref.transaction(tx_promo)
    except Exception:
        log.exception("Promo transaction failed")
        raise HTTPException(400, "Не удалось активировать промокод")
    if not transaction_result["ok"]:
        raise HTTPException(400, "Промокод уже использован, закончился или истёк")

    def upd(d):
        used = d.setdefault("used_promos", {})
        if code in used: return None
        used[code] = True
        if promo_type == "topup":
            if d.get("pending_topup_promo"):
                return None
            d["pending_topup_promo"] = {"code": code, "reward": reward, "claimedAt": int(time.time() * 1000)}
        elif results:
            inv = d.setdefault("inventory", {})
            for r in results:
                if r["type"] == "coin":
                    d["balance"] = int(d.get("balance", 0)) + r["amount"]
                    d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + r["amount"]
                else:
                    new_item = make_inv_item(r["item"])
                    inv[new_item["uid"]] = new_item
        else:
            d["balance"] = int(d.get("balance", 0)) + reward
            d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + reward
        return d
    if not atomic_update(uid, upd):
        def rollback(current):
            if not isinstance(current, dict): return current
            current["used"] = max(0, int(current.get("used", 0)) - 1)
            current.setdefault("claimed_users", {}).pop(uid, None)
            return current
        try: promo_ref.transaction(rollback)
        except Exception: log.exception("Promo rollback failed")
        raise HTTPException(400, "Ошибка активации")
    new_data = get_user_data(uid)
    return {"ok": True, "type": promo_type, "reward": reward,
            "results": results, "balance": new_data["balance"],
            "inventory": new_data["inventory"]}

@app.post("/api/claim_referral")
async def api_claim_referral(request: Request, user=Depends(current_user)):
    body = await request.json()
    ref_id = str(body.get("ref_id", "")).strip()
    ref_code = str(body.get("ref_code", "")).strip().upper()
    uid = str(user["id"])
    if ref_code:
        if not re.match(r"^[A-Z0-9_]{3,20}$", ref_code):
            raise HTTPException(400, "Неверный реферальный код")
        all_users = fbdb.reference("users").get() or {}
        ref_id = ref_code if ref_code.isdigit() and ref_code in all_users else next((str(k) for k, v in all_users.items() if isinstance(v, dict) and str(v.get("referral_code", "")).upper() == ref_code), "")
    if not ref_id or not ref_id.isdigit() or ref_id == uid:
        raise HTTPException(400, "Неверная реферальная ссылка")
    if not get_user_data(ref_id, strict=True):
        raise HTTPException(404, "Реферальный пользователь не найден")
    state = {"ok": False}
    def upd(d):
        if d.get("referralCaseClaimed") or d.get("refUsed"):
            return None
        if int(d.get("stats", {}).get("casesOpened", 0)) > 0:
            return None
        d["refUsed"] = True
        d["referralCaseClaimed"] = True
        d["referralCaseAvailable"] = True
        d["invited_by"] = ref_id
        d["balance"] = int(d.get("balance", 0)) + 2
        d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + 2
        state["ok"] = True
        return d
    if not atomic_update(uid, upd) or not state["ok"]:
        current = get_user_data(uid)
        if current.get("referralCaseClaimed"):
            return {"ok": True, "already_claimed": True, "referralCaseAvailable": bool(current.get("referralCaseAvailable"))}
        raise HTTPException(400, "Реферальный кейс доступен только новым игрокам и один раз")
    now_ms = int(time.time() * 1000)
    invited_name = str(user.get("first_name") or user.get("username") or f"Игрок #{uid}")[:64]
    invited_username = str(user.get("username") or "")[:40]
    cfg = tiktok_config()
    inviter_data = get_user_data(ref_id, strict=True) or {}
    tiktok_bonus = max(0, min(100000, int(cfg.get("referral_bonus", 10) or 0))) if inviter_data.get("is_tiktoker") else 0
    base_bonus = 4
    total_ref_bonus = base_bonus + tiktok_bonus
    def upd2(d):
        d["referrals"] = int(d.get("referrals", 0)) + 1
        d["ref_pending_earnings"] = int(d.get("ref_pending_earnings", 0) or 0) + total_ref_bonus
        d["ref_earnings"] = int(d.get("ref_earnings", 0) or 0) + total_ref_bonus
        d["stats"]["coinsReferralEarned"] = int(d["stats"].get("coinsReferralEarned", 0)) + total_ref_bonus
        d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + total_ref_bonus
        ledger = d.setdefault("ref_earnings_by_user", {})
        old_entry = ledger.get(uid, {})
        if not isinstance(old_entry, dict): old_entry = {}
        ledger[uid] = {"uid": uid, "name": invited_name, "username": invited_username,
                       "earned": int(old_entry.get("earned", 0) or 0) + total_ref_bonus,
                       "last_earned_at": now_ms}
        if tiktok_bonus:
            events = d.setdefault("referral_events", {})
            eid = "re_" + uuid.uuid4().hex[:12]
            events[eid] = {"id": eid, "amount": tiktok_bonus, "title": "Одноразовый бонус TikToker за реферала",
                           "description": f"За регистрацию реферала {invited_name} начислено дополнительно {tiktok_bonus} монет.",
                           "kind": "tiktoker_signup", "ts": now_ms, "referral_uid": uid}
        return d
    atomic_update(ref_id, upd2)
    log_user_activity(uid, "referral_joined", {"referrer_uid": ref_id})
    return {"ok": True, "bonus": 2, "tiktoker_bonus": tiktok_bonus, "referralCaseAvailable": True}

@app.get("/api/user_profile/{target_uid}")
async def api_user_profile(target_uid: str, user=Depends(current_user)):
    if not target_uid or target_uid in ("undefined", "null"):
        raise HTTPException(400, "Неверный ID игрока")
    data = get_user_data(target_uid, strict=True)
    if data is None: raise HTTPException(404, "Игрок не найден в базе данных")
    medals = get_user_medals(target_uid) if not data.get("medals_hidden") else []
    return {"uid": target_uid, "balance": int(data.get("balance", 0) or 0),
            "inventory": data.get("inventory") or {}, "stats": data.get("stats") or {},
            "lastFree": int(data.get("lastFree", 0) or 0), "lastUser": int(data.get("lastUser", 0) or 0),
            "medals": medals, "medals_hidden": bool(data.get("medals_hidden")),
            "username": data.get("username", ""), "first_name": data.get("first_name", ""),
            "photo_url": data.get("photo_url", ""),
            "top_drop_all_time": get_user_top_drop(target_uid)}

@app.post("/api/topup-promo/validate")
async def api_validate_topup_promo(request: Request, user=Depends(current_user)):
    body = await request.json()
    code = str(body.get("code") or "").strip().upper()
    if not code:
        raise HTTPException(400, "Введите промокод")
    try:
        promo = validate_topup_promo(code, str(user["id"]))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "code": promo["code"], "reward": promo["reward"]}

@app.post("/api/create-invoice-link")
async def create_invoice(request: Request, user=Depends(current_user)):
    if not bot: raise HTTPException(503, "bot off")
    body = await request.json()
    pack_id = body.get("package_id")
    pack = STARS_PACKAGES.get(pack_id)
    if not pack: raise HTTPException(400, "Неизвестный пакет")
    uid = str(user["id"])
    promo_code = str(body.get("promo_code") or "").strip().upper()
    promo = None
    if promo_code:
        try:
            promo = validate_topup_promo(promo_code, uid)
        except ValueError as e:
            raise HTTPException(400, str(e))
    payload_data = {"package_id": pack_id, "coins": pack["coins"]}
    if promo:
        payload_data.update({"promo_code": promo["code"], "promo_reward": promo["reward"]})
    payload = json.dumps(payload_data, separators=(",", ":"))
    try:
        link = await bot.create_invoice_link(
            title=f"{pack['coins']} монет",
            description=(f"Пакет монет для Brainrots Funny + промо {promo['reward']}%" if promo else "Пакет монет для Brainrots Funny"),
            payload=payload, currency="XTR",
            prices=[LabeledPrice(label=f"{pack['coins']} coins", amount=pack["stars"])],
            provider_token="",
        )
    except Exception as e:
        log.exception("create_invoice error")
        raise HTTPException(500, "Не удалось создать счёт Telegram")
    return {"invoice_link": link, "stars": pack["stars"], "coins": pack["coins"],
            "promo_code": promo["code"] if promo else "", "promo_reward": promo["reward"] if promo else 0}

@app.get("/api/medals")
async def api_medals():
    return {"medals": list(get_medals_dict().values())}

@app.post("/api/me/medals/toggle")
async def api_toggle_medals(request: Request, user=Depends(current_user)):
    body = await request.json()
    hidden = bool(body.get("hidden", False))
    uid = str(user["id"])
    def upd(d):
        d["medals_hidden"] = hidden
        return d
    atomic_update(uid, upd)
    return {"ok": True, "hidden": hidden}

@app.post("/api/referral/code")
async def api_referral_set_code(request: Request, user=Depends(current_user)):
    if DEMO_MODE.get(): raise HTTPException(403, "В демо-режиме нельзя менять настоящий реферальный код")
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    if not re.match(r"^[A-Z0-9_]{3,20}$", code):
        raise HTTPException(400, "Код: 3–20 символов, только A–Z, 0–9 и _")
    uid = str(user["id"])
    users = fbdb.reference("users").get() or {}
    if code in users and str(code) != uid:
        raise HTTPException(409, "Этот реферальный код уже занят")
    for other_uid, entry in users.items():
        if str(other_uid) != uid and isinstance(entry, dict) and str(entry.get("referral_code", "")).upper() == code:
            raise HTTPException(409, "Этот реферальный код уже занят")
    code_ref = fbdb.reference(f"meta/reserved_referral_codes/{code}")
    reserve = {"ok": False}
    def reserve_tx(current):
        reserve["ok"] = False
        if current and str(current) != uid: return None
        reserve["ok"] = True
        return uid
    code_ref.transaction(reserve_tx)
    if not reserve["ok"]: raise HTTPException(409, "Этот реферальный код уже занят")
    old_code = str((users.get(uid) or {}).get("referral_code", "")).upper()
    def upd(d):
        d["referral_code"] = code
        return d
    if not atomic_update(uid, upd):
        try: code_ref.delete()
        except Exception: pass
        raise HTTPException(500, "Не удалось сохранить код")
    if old_code and old_code != code:
        try:
            old_ref = fbdb.reference(f"meta/reserved_referral_codes/{old_code}")
            if str(old_ref.get() or "") == uid: old_ref.delete()
        except Exception: pass
    return {"ok": True, "code": code, "invite_link": f"https://t.me/{BOT_USERNAME}?startapp=refcode_{code}"}

@app.get("/api/referral/info")
async def api_referral_info(user=Depends(current_user)):
    uid = str(user["id"])
    data = get_user_data(uid)
    invited = int(data.get("referrals", 0))
    lvl = get_referral_level(invited)
    next_lvl = None
    for L in REFERRAL_LEVELS:
        if L["invited"] > invited: next_lvl = L; break
    promos = data.get("created_promos", {}) or {}
    my_promo_list = []
    for code in promos:
        try:
            p = fbdb.reference(f"promos/{code}").get()
            if p: my_promo_list.append({"code": code, **p})
        except Exception: pass

    # Build the complete list of players who used this user's referral link.
    invited_players = []
    try:
        all_users = fbdb.reference("users").get() or {}
        ledger = data.get("ref_earnings_by_user", {}) or {}
        for invited_uid, invited_data in all_users.items():
            if not isinstance(invited_data, dict) or str(invited_data.get("invited_by") or "") != uid:
                continue
            entry = ledger.get(str(invited_uid), {}) if isinstance(ledger, dict) else {}
            if not isinstance(entry, dict): entry = {}
            invited_players.append({
                "uid": str(invited_uid),
                "name": str(invited_data.get("first_name") or entry.get("name") or "Игрок")[:64],
                "username": str(invited_data.get("username") or entry.get("username") or "")[:40],
                "earned": int(entry.get("earned", 0) or 0),
                "last_earned_at": int(entry.get("last_earned_at", 0) or 0),
            })
        invited_players.sort(key=lambda item: (item["earned"], item["name"].lower()), reverse=True)
    except Exception:
        log.exception("Could not build referral invitee list uid=%s", uid)

    now_ms = int(time.time() * 1000)
    last_withdrawal = int(data.get("ref_last_withdrawal_at", 0) or 0)
    next_withdrawal = last_withdrawal + REFERRAL_WITHDRAW_COOLDOWN_MS if last_withdrawal else 0
    cooldown_ready = not next_withdrawal or now_ms >= next_withdrawal
    referral_code = str(data.get("referral_code") or uid)
    referral_events = list((data.get("referral_events") or {}).values()) if isinstance(data.get("referral_events"), dict) else []
    referral_events.sort(key=lambda x: int(x.get("ts", 0) or 0), reverse=True)
    return {
        "referrals": invited, "level": lvl, "next_level": next_lvl,
        "ref_earnings": int(data.get("ref_earnings", 0) or 0),
        "ref_pending_earnings": int(data.get("ref_pending_earnings", 0) or 0),
        "ref_last_withdrawal_at": last_withdrawal,
        "ref_next_withdrawal_at": next_withdrawal,
        "referral_code": referral_code,
        "is_tiktoker": bool(data.get("is_tiktoker")),
        "referral_events": referral_events[:100],
        "ref_can_withdraw": bool(int(data.get("ref_pending_earnings", 0) or 0) > 0 and cooldown_ready),
        "invitees": invited_players,
        "levels": REFERRAL_LEVELS,
        "my_promos": my_promo_list,
        "bot_username": BOT_USERNAME,
        "invite_link": f"https://t.me/{BOT_USERNAME}?startapp=refcode_{referral_code}",
    }

@app.post("/api/referral/withdraw")
async def api_referral_withdraw(user=Depends(current_user)):
    if not FIREBASE_OK:
        raise HTTPException(503, "Реферальная система временно недоступна")
    uid = str(user["id"])
    now_ms = int(time.time() * 1000)
    result = {"ok": False, "amount": 0, "next_withdrawal_at": 0, "error": "Нет монет для вывода"}
    def upd(d):
        pending = int(d.get("ref_pending_earnings", 0) or 0)
        last = int(d.get("ref_last_withdrawal_at", 0) or 0)
        next_at = last + REFERRAL_WITHDRAW_COOLDOWN_MS if last else 0
        if pending <= 0:
            result["error"] = "Пока нет заработанных реферальных монет"
            result["next_withdrawal_at"] = next_at
            return None
        if next_at and now_ms < next_at:
            result["error"] = "Вывод доступен раз в 3 дня"
            result["next_withdrawal_at"] = next_at
            return None
        d["balance"] = int(d.get("balance", 0) or 0) + pending
        d["ref_pending_earnings"] = 0
        d["ref_last_withdrawal_at"] = now_ms
        result.update({"ok": True, "amount": pending, "balance": d["balance"],
                       "next_withdrawal_at": now_ms + REFERRAL_WITHDRAW_COOLDOWN_MS, "error": ""})
        return d
    atomic_update(uid, upd)
    if not result["ok"]:
        raise HTTPException(400, result["error"])
    return result

@app.post("/api/referral/create_promo")
async def api_referral_create_promo(request: Request, user=Depends(current_user)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    ptype = body.get("type", "coins")
    reward = int(body.get("reward", 0))
    case_id = str(body.get("case_id", ""))
    max_uses = int(body.get("max_uses", 1))

    if not code or not re.match(r"^[A-Z0-9_-]{2,32}$", code):
        raise HTTPException(400, "Код 2-32 символа (A-Z, 0-9, _, -)")
    if max_uses < 1 or max_uses > 10000:
        raise HTTPException(400, "Использований 1..10000")
    if ptype not in ("coins", "case"):
        raise HTTPException(400, "Неверный тип")

    if ptype == "coins":
        if reward < 1 or reward > 10000:
            raise HTTPException(400, "Награда 1..10000")
        cost_per_use = reward
    else:
        cases = get_cases_dict()
        if case_id not in cases: raise HTTPException(400, "Кейс не найден")
        cost_per_use = int(cases[case_id].get("price", 0)) or 1
        reward = 0

    total_cost = cost_per_use * max_uses
    uid = str(user["id"])
    data = get_user_data(uid)
    if int(data.get("balance", 0)) < total_cost:
        raise HTTPException(400, f"Нужно {total_cost} монет")

    if fbdb.reference(f"promos/{code}").get():
        raise HTTPException(400, "Промокод уже существует")

    def upd(d):
        if int(d.get("balance", 0)) < total_cost: return None
        d["balance"] = int(d.get("balance", 0)) - total_cost
        created = d.setdefault("created_promos", {})
        created[code] = {"ts": int(time.time() * 1000), "cost": total_cost}
        return d
    if not atomic_update(uid, upd):
        raise HTTPException(400, "Ошибка списания")

    fbdb.reference(f"promos/{code}").set({
        "reward": reward, "max_uses": max_uses, "used": 0,
        "type": ptype, "case_id": case_id if ptype == "case" else "",
        "createdAt": int(time.time() * 1000), "createdBy": uid,
    })
    return {"ok": True, "code": code, "cost": total_cost}

@app.get("/api/withdraw/options")
async def api_withdraw_options(user=Depends(current_user)):
    uid = str(user["id"])
    data = get_user_data(uid)
    inv = data.get("inventory", {}) or {}
    items_dict = get_items_dict()
    wd_ids = get_withdrawable_ids()
    garama_price = get_garama_price()
    min_withdraw_value = garama_price * 2
    deposit_status = get_withdrawal_deposit_status(uid, data)
    avail = []
    total_val = 0
    for iuid, it in inv.items():
        live_price = int(items_dict.get(it.get("id"), {}).get("price", it.get("price", 0)))
        if live_price >= garama_price and not it.get("bought") and not it.get("withdraw_request"):
            live_it = dict(it)
            live_it["price"] = live_price
            avail.append({"uid": iuid, **live_it, "can_withdraw": it.get("id") in wd_ids})
            total_val += live_price
    withdrawable_defs = [it for it in items_dict.values() if it["id"] in wd_ids]
    return {
        "available": avail,
        "withdrawable_items": withdrawable_defs,
        "min_value": min_withdraw_value,
        "total_available_value": total_val,
        "garama_price": garama_price,
        **deposit_status,
    }

@app.post("/api/withdraw/exchange")
async def api_withdraw_exchange(request: Request, user=Depends(current_user)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    source_uids = body.get("source_uids", [])
    target_ids = body.get("target_ids", [])
    if (not isinstance(source_uids, list) or not source_uids or len(set(source_uids)) != len(source_uids)
            or not isinstance(target_ids, list) or not target_ids):
        raise HTTPException(400, "Выберите корректные предметы для обмена")
    
    items_dict = get_items_dict()
    wd_ids = get_withdrawable_ids()
    uid = str(user["id"])
    data = get_user_data(uid)
    inv = data.get("inventory", {}) or {}
    
    source_total = 0
    for suid in source_uids:
        if suid not in inv: raise HTTPException(400, "Исходный предмет не найден")
        source_item = inv[suid]
        if source_item.get("bought"):
            raise HTTPException(400, "Купленные предметы нельзя обменять")
        source_price = int(items_dict.get(source_item["id"], {}).get("price", source_item.get("price", 0)))
        if source_price < get_garama_price():
            raise HTTPException(400, "Для обмена подходят предметы стоимостью не ниже Garama")
        source_total += source_price
        
    target_total = 0
    targets = []
    for tid in target_ids:
        if tid not in wd_ids:
            raise HTTPException(400, f"Предмет {tid} не подходит для обмена")
        tgt = items_dict.get(tid)
        if not tgt: raise HTTPException(400, f"Неизвестный предмет {tid}")
        targets.append(tgt)
        target_total += int(tgt["price"])
        
    if target_total > source_total:
        raise HTTPException(400, "Цели дороже источников")
        
    remainder = source_total - target_total

    def upd(d):
        inv2 = d.get("inventory", {})
        for suid in source_uids:
            if suid not in inv2: return None
        for suid in source_uids: del inv2[suid]
        for tgt in targets:
            new_it = make_inv_item(tgt)
            inv2[new_it["uid"]] = new_it
        d["balance"] = int(d.get("balance", 0)) + remainder
        return d
    if not atomic_update(uid, upd): raise HTTPException(400, "Ошибка обмена")
    new_data = get_user_data(uid)
    return {"ok": True, "balance": new_data["balance"], "inventory": new_data["inventory"], "remainder": remainder}

@app.post("/api/withdraw/request")
async def api_withdraw_request(request: Request, user=Depends(current_user)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    item_uids = body.get("item_uids", [])
    nick = str(body.get("nick", "")).strip()
    if not isinstance(item_uids, list) or not item_uids or len(set(item_uids)) != len(item_uids) or not nick:
        raise HTTPException(400, "Выберите предметы и укажите ник")
    if len(nick) < 2 or len(nick) > 64: raise HTTPException(400, "Ник 2..64 символа")
    uid = str(user["id"])
    data = get_user_data(uid)
    deposit_status = get_withdrawal_deposit_status(uid, data)
    if not deposit_status["withdraw_unlocked"]:
        raise HTTPException(403, f"Чтобы вывести брейнротов, сначала пополните аккаунт брейнротами минимум на {deposit_status['deposit_required']} монет (2 Garama). Подтверждено: {deposit_status['deposit_value']}. Осталось: {deposit_status['deposit_remaining']}.")
    inv = data.get("inventory", {}) or {}
    items_dict = get_items_dict()
    wd_ids = get_withdrawable_ids()
    min_withdraw_value = get_garama_price() * 2
    total = 0
    selected = []
    for iuid in item_uids:
        if iuid not in inv: raise HTTPException(400, "Предмет не найден")
        it = inv[iuid]
        if it.get("id") not in wd_ids or it.get("bought"):
            raise HTTPException(400, f"Предмет {it.get('name')} нельзя вывести")
        live_it = dict(it)
        live_it["uid"] = iuid
        live_it["price"] = items_dict.get(it["id"], {}).get("price", it.get("price", 0))
        if it.get("withdraw_request"):
            raise HTTPException(400, "Предмет уже находится в заявке на вывод")
        selected.append(live_it)
        total += int(live_it["price"])
    if total < min_withdraw_value:
        raise HTTPException(400, f"Минимум {min_withdraw_value} монет (стоимость двух Garama по текущей цене)")

    rid = "wr_" + uuid.uuid4().hex[:10]
    def upd(d):
        inv2 = d.get("inventory", {})
        for iuid in item_uids:
            if iuid not in inv2 or inv2[iuid].get("withdraw_request"):
                return None
        for iuid in item_uids:
            inv2[iuid]["withdraw_request"] = rid
            inv2[iuid]["withdraw_status"] = "pending"
        return d
    if not atomic_update(uid, upd): raise HTTPException(400, "Предмет уже зарезервирован или инвентарь изменился")

    fbdb.reference(f"withdraw_requests/{rid}").set({
        "id": rid, "user_uid": uid, "nick": nick,
        "items": [{"uid": i.get("uid"), "id": i["id"], "name": i["name"], "price": i["price"], "img": i.get("img", "")} for i in selected],
        "total": total, "status": "pending",
        "created_at": int(time.time() * 1000),
        "scheduled_at": 0, "comment": "",
    })
    return {"ok": True, "request_id": rid, "total": total}

@app.get("/api/withdraw/my_requests")
async def api_withdraw_my(user=Depends(current_user)):
    if not FIREBASE_OK: return {"requests": []}
    uid = str(user["id"])
    try:
        allr = fbdb.reference("withdraw_requests").get() or {}
        return {"requests": [r for r in allr.values() if isinstance(r, dict) and r.get("user_uid") == uid]}
    except Exception: return {"requests": []}

@app.post("/api/withdraw/cancel")
async def api_withdraw_cancel_user(request: Request, user=Depends(current_user)):
    body = await request.json()
    rid = str(body.get("id", ""))
    uid = str(user["id"])
    req_ref = fbdb.reference(f"withdraw_requests/{rid}")
    req = req_ref.get()
    if not req or req.get("user_uid") != uid: raise HTTPException(403, "Нет доступа")
    if req.get("status") not in ("pending", "scheduled"): raise HTTPException(400, "Нельзя отменить")
    
    def upd(d):
        inv = d.setdefault("inventory", {})
        for it in req.get("items", []):
            item_uid = it.get("uid")
            if item_uid and item_uid in inv and inv[item_uid].get("withdraw_request") == rid:
                inv[item_uid].pop("withdraw_request", None)
                inv[item_uid].pop("withdraw_status", None)
        return d
    if not atomic_update(uid, upd): raise HTTPException(409, "Не удалось освободить предметы")
    req_ref.update({"status": "cancelled"})
    return {"ok": True}

@app.get("/api/deposit/options")
async def api_deposit_options(user=Depends(current_user)):
    items_dict = get_items_dict()
    dep_ids = get_depositable_ids()
    available = [it for it in items_dict.values() if it["id"] in dep_ids]
    return {"available": available, "min_value": get_garama_price()}

def validate_deposit_promo(code: str, uid: str) -> dict | None:
    code = str(code or "").strip().upper()
    if not code: return None
    if not FIREBASE_OK: raise ValueError("База данных временно недоступна")
    promo = fbdb.reference(f"promos/{code}").get()
    if not isinstance(promo, dict) or promo.get("type") != "deposit": raise ValueError("Этот промокод не подходит для пополнения брейнротами")
    now_ms = int(time.time() * 1000)
    exp = int(promo.get("expiresAt", 0) or 0)
    if exp and exp <= now_ms: raise ValueError("Срок действия промокода истёк")
    reward = int(promo.get("reward", 0) or 0)
    if not 1 <= reward <= 1000: raise ValueError("Некорректный процент бонуса")
    max_uses, used = int(promo.get("max_uses", 0) or 0), int(promo.get("used", 0) or 0)
    if max_uses > 0 and used >= max_uses: raise ValueError("Лимит активаций промокода исчерпан")
    if (promo.get("claimed_users") or {}).get(uid): raise ValueError("Вы уже использовали этот промокод")
    if code in ((get_user_data(uid) or _default_user()).get("used_promos") or {}): raise ValueError("Вы уже использовали этот промокод")
    return {"code": code, "reward": reward}

@app.post("/api/deposit/request")
async def api_deposit_request(request: Request, user=Depends(current_user)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    nick = str(body.get("nick", "")).strip()
    promo_code = str(body.get("promo_code", "")).strip().upper()[:32]
    raw_items = body.get("items")
    if raw_items is None:
        raw_items = [{"item_id": body.get("item_id", ""), "quantity": 1}]
    if not isinstance(raw_items, list) or not raw_items or len(raw_items) > 50:
        raise HTTPException(400, "Добавьте хотя бы один предмет")
    if not nick or len(nick) < 2 or len(nick) > 64:
        raise HTTPException(400, "Укажите ник (2–64 символа)")
    items_dict = get_items_dict()
    depositable = get_depositable_ids()
    selected = []
    for row in raw_items:
        item_id = str((row or {}).get("item_id", ""))
        try: quantity = int((row or {}).get("quantity", 1))
        except Exception: quantity = 0
        if item_id not in items_dict or item_id not in depositable:
            raise HTTPException(400, f"Предмет {item_id or 'неизвестен'} нельзя получить через пополнение")
        if quantity < 1 or quantity > 100:
            raise HTTPException(400, "Количество каждого предмета должно быть от 1 до 100")
        item = items_dict[item_id]
        selected.append({"item_id": item_id, "item_name": item["name"], "item_price": int(item["price"]), "quantity": quantity, "img": item.get("img", "")})
    uid = str(user["id"])
    promo = None
    if promo_code:
        try: promo = validate_deposit_promo(promo_code, uid)
        except ValueError as e: raise HTTPException(400, str(e))
    rid = "dp_" + uuid.uuid4().hex[:10]
    base_value = sum(int(x["item_price"]) * int(x["quantity"]) for x in selected)
    promo_pct = int(promo["reward"]) if promo else 0
    expected_bonus = int(base_value * promo_pct / 100)
    fbdb.reference(f"deposit_requests/{rid}").set({
        "id": rid, "user_uid": uid, "nick": nick, "items": selected,
        "item_id": selected[0]["item_id"], "item_name": selected[0]["item_name"],
        "item_price": selected[0]["item_price"], "base_value": base_value,
        "promo_code": promo_code, "promo_reward": promo_pct,
        "status": "pending", "scheduled_at": 0,
        "created_at": int(time.time() * 1000), "comment": "",
    })
    return {"ok": True, "request_id": rid, "items_count": sum(x["quantity"] for x in selected),
            "base_value": base_value, "expected_bonus": expected_bonus,
            "expected_coins": base_value + expected_bonus, "promo_reward": promo_pct}

@app.get("/api/deposit/my_requests")
async def api_deposit_my(user=Depends(current_user)):
    if not FIREBASE_OK: return {"requests": []}
    uid = str(user["id"])
    try:
        allr = fbdb.reference("deposit_requests").get() or {}
        return {"requests": [r for r in allr.values() if isinstance(r, dict) and r.get("user_uid") == uid]}
    except Exception: return {"requests": []}

@app.post("/api/deposit/cancel")
async def api_deposit_cancel_user(request: Request, user=Depends(current_user)):
    body = await request.json()
    rid = str(body.get("id", ""))
    uid = str(user["id"])
    req_ref = fbdb.reference(f"deposit_requests/{rid}")
    req = req_ref.get()
    if not req or req.get("user_uid") != uid: raise HTTPException(403, "Нет доступа")
    if req.get("status") != "pending": raise HTTPException(400, "Нельзя отменить")
    req_ref.update({"status": "cancelled"})
    return {"ok": True}

@app.get("/api/mutations")
async def api_mutations():
    if not FIREBASE_OK: return {"mutations": {}}
    return {"mutations": fbdb.reference("meta/mutations").get() or {}}

@app.post("/api/admin/mutation/create")
async def admin_mutation_create(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    mid = str(body.get("id", "")).strip().lower()
    if not re.match(r"^[a-z0-9_]{2,32}$", mid): raise HTTPException(400, "ID мутации: a-z, 0-9, _ (2–32)")
    name = str(body.get("name", "")).strip()[:48]
    img = str(body.get("img", "")).strip()[:256]
    if not name or not img: raise HTTPException(400, "Укажите название и путь к изображению")
    try: price = int(body.get("price", 0) or 0)
    except Exception: price = 0
    if price < 1: raise HTTPException(400, "Укажите цену мутации больше 0")
    fbdb.reference(f"meta/mutations/{mid}").set({"name": name, "img": img, "price": price,
        "rarity": body.get("rarity", "") if body.get("rarity") in RARITIES else ""})
    return {"ok": True, "id": mid}

@app.post("/api/admin/mutation/assign")
async def admin_mutation_assign(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json(); iid = str(body.get("item_id", "")); mid = str(body.get("mutation_id", ""))
    if iid not in get_items_dict(): raise HTTPException(400, "Брейнрот не найден")
    if not fbdb.reference(f"meta/mutations/{mid}").get(): raise HTTPException(400, "Мутация не найдена")
    fbdb.reference(f"meta/item_mutations/{iid}/{mid}").set(True)
    return {"ok": True}

@app.post("/api/admin/mutation/unassign")
async def admin_mutation_unassign(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json(); iid = str(body.get("item_id", "")); mid = str(body.get("mutation_id", ""))
    fbdb.reference(f"meta/item_mutations/{iid}/{mid}").delete()
    return {"ok": True}

@app.post("/api/admin/mutation/delete")
async def admin_mutation_delete(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json(); mid = str(body.get("mutation_id", ""))
    if not mid: raise HTTPException(400, "Нет ID мутации")
    fbdb.reference(f"meta/mutations/{mid}").delete()
    all_links = fbdb.reference("meta/item_mutations").get() or {}
    for iid, links in all_links.items():
        if isinstance(links, dict) and mid in links: fbdb.reference(f"meta/item_mutations/{iid}/{mid}").delete()
    return {"ok": True}

@app.get("/api/admin/items")
async def admin_get_items(user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    return {"items": list(get_items_dict().values())}

@app.post("/api/admin/item/update")
async def admin_update_item(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    item_id = body.get("item_id")
    if not item_id: raise HTTPException(400, "no item_id")
    update = {}
    if "price" in body:
        p = int(body["price"])
        if p < 0: raise HTTPException(400, "Цена < 0")
        update["price"] = p
    if "rarity" in body:
        if body["rarity"] not in RARITIES: raise HTTPException(400, "Неверная редкость")
        update["rarity"] = body["rarity"]
    if "name" in body: update["name"] = str(body["name"])[:64]
    if "img" in body: update["img"] = str(body["img"])[:256]
    if "emoji" in body: update["emoji"] = str(body["emoji"])[:8]
    fbdb.reference(f"meta/items_overrides/{item_id}").update(update)
    return {"ok": True}

@app.post("/api/admin/item/create")
async def admin_create_item(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    iid = str(body.get("id", "")).strip().lower()
    if not iid or not re.match(r"^[a-z0-9_]{2,32}$", iid):
        raise HTTPException(400, "ID 2..32 (a-z, 0-9, _)")
    if iid in {i["id"] for i in DEFAULT_ITEMS} or fbdb.reference(f"meta/items_extra/{iid}").get():
        raise HTTPException(400, "ID уже существует")
    is_mutation = bool(body.get("is_mutation"))
    if is_mutation and fbdb.reference(f"meta/mutations/{iid}").get():
        raise HTTPException(400, "ID мутации уже существует — придумайте другой")
    if not is_mutation and fbdb.reference(f"meta/items_extra/{iid}").get():
        raise HTTPException(400, "ID брейнрота уже существует")
    name = str(body.get("name", iid))[:64]
    price = max(1, int(body.get("price", 1)))
    rarity = body.get("rarity", "common") if body.get("rarity") in RARITIES else "common"
    img = str(body.get("img", ""))[:256]
    emoji = str(body.get("emoji", "🧠"))[:8]
    if is_mutation:
        base_id = str(body.get("base_item_id", ""))
        mutation_type_id = str(body.get("mutation_type_id", "")).strip().lower()
        if base_id not in get_items_dict(): raise HTTPException(400, "Выберите исходного брейнрота")
        if mutation_type_id not in EVENT_TYPES: raise HTTPException(400, "Выберите тип мутации для значка")
        mutation_type = EVENT_TYPES[mutation_type_id]
        fbdb.reference(f"meta/mutations/{iid}").set({
            "name": name, "img": img, "price": price, "rarity": rarity, "emoji": emoji,
            "mutation_type_id": mutation_type_id,
            "mutation_icon": mutation_type["img"],
            "mutation_color": mutation_type["color"],
        })
        fbdb.reference(f"meta/item_mutations/{base_id}/{iid}").set(True)
        return {"ok": True, "id": iid, "is_mutation": True, "base_item_id": base_id, "mutation_type_id": mutation_type_id}
    fbdb.reference(f"meta/items_extra/{iid}").set({"name": name, "price": price, "rarity": rarity, "img": img, "emoji": emoji})
    return {"ok": True, "id": iid, "is_mutation": False}

@app.post("/api/admin/item/delete")
async def admin_delete_item(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    iid = str(body.get("item_id", ""))
    if not iid: raise HTTPException(400, "no item_id")
    if iid in {i["id"] for i in DEFAULT_ITEMS}:
        fbdb.reference(f"meta/items_overrides/{iid}").update({"deleted": True})
    else:
        fbdb.reference(f"meta/items_extra/{iid}").delete()
    return {"ok": True}

@app.post("/api/admin/case/save")
async def admin_case_save(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    cid = str(body.get("id", "")).strip()
    if not cid or not re.match(r"^[a-z0-9_]{2,32}$", cid):
        raise HTTPException(400, "ID кейса 2..32 (a-z, 0-9, _)")
    case = {
        "id": cid,
        "name": str(body.get("name", cid))[:64],
        "section": str(body.get("section", "shop")),
        "price": max(0, int(body.get("price", 0))),
        "img": str(body.get("img", ""))[:256],
        "emoji": str(body.get("emoji", "📦"))[:8],
        "order": int(body.get("order", 0)),
        "coinChance": max(0, min(100, float(body.get("coinChance", 0)))),
        "coins": body.get("coins", []),
        "items": body.get("items", []),
        "tiktoker_share_enabled": bool(body.get("tiktoker_share_enabled", False)),
        "tiktoker_uid": str(body.get("tiktoker_uid", ""))[:32],
        "tiktoker_share_pct": max(0.0, min(100.0, float(body.get("tiktoker_share_pct", 0) or 0))),
    }
    if case["tiktoker_share_enabled"]:
        creator = get_user_data(case["tiktoker_uid"], strict=True) if case["tiktoker_uid"] else None
        if not creator or not creator.get("is_tiktoker"):
            raise HTTPException(400, "Выберите пользователя, которому админ назначил статус TikToker")
        if case["price"] <= 0 or case["tiktoker_share_pct"] <= 0:
            raise HTTPException(400, "Для реферального кейса укажите цену и процент больше 0")
    fbdb.reference(f"meta/cases/{cid}").set(case)
    return {"ok": True, "case": case}

@app.post("/api/admin/case/delete")
async def admin_case_delete(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    cid = str(body.get("id", ""))
    if not cid: raise HTTPException(400, "no id")
    if cid in DEFAULT_CASES:
        fbdb.reference(f"meta/cases/{cid}").update({"deleted": True})
    else:
        fbdb.reference(f"meta/cases/{cid}").delete()
    return {"ok": True}

@app.post("/api/admin/section/save")
async def admin_section_save(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    sid = str(body.get("id", "")).strip()
    if not sid or not re.match(r"^[a-z0-9_]{2,32}$", sid):
        raise HTTPException(400, "ID секции 2..32")
    sec = {
        "id": sid,
        "name": str(body.get("name", sid))[:64],
        "order": int(body.get("order", 0)),
        "icon": str(body.get("icon", "📁"))[:8],
    }
    fbdb.reference(f"meta/sections/{sid}").set(sec)
    return {"ok": True, "section": sec}

@app.post("/api/admin/section/delete")
async def admin_section_delete(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    sid = str(body.get("id", ""))
    if not sid: raise HTTPException(400, "no id")
    if sid in {s["id"] for s in DEFAULT_SECTIONS}:
        fbdb.reference(f"meta/sections/{sid}").update({"deleted": True})
    else:
        fbdb.reference(f"meta/sections/{sid}").delete()
    return {"ok": True}

@app.post("/api/admin/medal/save")
async def admin_medal_save(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    mid = str(body.get("id", "")).strip()
    if not mid or not re.match(r"^[a-z0-9_]{2,32}$", mid):
        raise HTTPException(400, "ID медали 2..32")
    medal = {
        "id": mid,
        "name": str(body.get("name", mid))[:64],
        "description": str(body.get("description", ""))[:512],
        "icon": str(body.get("icon", "🏅"))[:8],
        "img": str(body.get("img", ""))[:256],
        "color": str(body.get("color", "#fbbf24"))[:16],
    }
    fbdb.reference(f"meta/medals/{mid}").set(medal)
    return {"ok": True, "medal": medal}

@app.post("/api/admin/medal/delete")
async def admin_medal_delete(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    mid = str(body.get("id", ""))
    if not mid: raise HTTPException(400, "no id")
    fbdb.reference(f"meta/medals/{mid}").delete()
    return {"ok": True}

@app.post("/api/admin/medal/give")
async def admin_medal_give(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    target_uid = str(body.get("user_id", "")).strip()
    mid = str(body.get("medal_id", "")).strip()
    if not target_uid or not mid: raise HTTPException(400, "user_id и medal_id обязательны")
    medal = fbdb.reference(f"meta/medals/{mid}").get()
    if not medal: raise HTTPException(404, "Медаль не найдена")
    def upd(d):
        d.setdefault("medals", {})[mid] = True
        return d
    if not atomic_update(target_uid, upd): raise HTTPException(400, "Ошибка")
    return {"ok": True}

@app.post("/api/admin/medal/remove")
async def admin_medal_remove(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    target_uid = str(body.get("user_id", "")).strip()
    mid = str(body.get("medal_id", "")).strip()
    def upd(d):
        m = d.get("medals", {})
        if mid in m: del m[mid]
        return d
    if not atomic_update(target_uid, upd): raise HTTPException(400, "Ошибка")
    return {"ok": True}

@app.post("/api/admin/event")
async def admin_set_event(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    ev_type = body.get("type")
    if ev_type is None or ev_type == "":
        fbdb.reference("meta/event").delete()
        return {"ok": True, "event": None}
    if ev_type not in EVENT_TYPES: raise HTTPException(400, "unknown event type")
    try: duration_minutes = int(body.get("duration_minutes", 60))
    except: raise HTTPException(400, "bad duration")
    if duration_minutes < 1 or duration_minutes > MAX_EVENT_MINUTES:
        raise HTTPException(400, f"duration 1..{MAX_EVENT_MINUTES}")
    now = int(time.time() * 1000)
    meta = EVENT_TYPES[ev_type]
    ev = {"type": ev_type, "name": meta["name"], "multiplier": meta["multiplier"],
          "color": meta["color"], "img": meta["img"], "startedAt": now,
          "endsAt": now + duration_minutes * 60 * 1000, "startedBy": str(user["id"])}
    fbdb.reference("meta/event").set(ev)
    return {"ok": True, "event": ev}

@app.post("/api/admin/promo")
async def admin_create_promo(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    reward = int(body.get("reward", 0))
    max_uses = int(body.get("max_uses", 0))
    promo_type = str(body.get("type", "coins"))
    if not code or len(code) < 2 or len(code) > 32: raise HTTPException(400, "Код 2..32")
    if not all(c.isalnum() or c in "_-" for c in code): raise HTTPException(400, "Только буквы/цифры/_/-")
    if promo_type not in ("coins", "topup", "deposit"): raise HTTPException(400, "Выберите монеты, бонус пополнения или бонус пополнения брейнротами")
    if promo_type in ("topup", "deposit"):
        if reward < 1 or reward > 1000: raise HTTPException(400, "Бонус пополнения 1..1000%")
        if max_uses < 0 or max_uses > MAX_PROMO_USES: raise HTTPException(400, "Использований 0..1000000 (0 = безлимит)")
    else:
        if reward <= 0 or reward > MAX_PROMO_REWARD: raise HTTPException(400, f"Награда 1..{MAX_PROMO_REWARD}")
        if max_uses < 1 or max_uses > MAX_PROMO_USES: raise HTTPException(400, f"Использований 1..{MAX_PROMO_USES}")
    ref = fbdb.reference(f"promos/{code}")
    if ref.get(): raise HTTPException(400, "Промокод уже существует")
    ref.set({"reward": reward, "max_uses": max_uses, "used": 0,
             "type": promo_type, "case_id": "", "claimed_users": {},
             "createdAt": int(time.time() * 1000), "createdBy": str(user["id"])})
    return {"ok": True, "code": code, "type": promo_type}

@app.get("/api/admin/promos")
async def admin_list_promos(user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    try: promos = fbdb.reference("promos").get() or {}
    except: promos = {}
    result = []
    for code, p in promos.items():
        if not isinstance(p, dict): continue
        result.append({"code": code, "reward": p.get("reward", 0), "used": p.get("used", 0),
                       "max_uses": p.get("max_uses", 0), "createdAt": p.get("createdAt", 0),
                       "expiresAt": p.get("expiresAt", 0), "type": p.get("type", "coins"),
                       "case_id": p.get("case_id", "")})
    result.sort(key=lambda x: x.get("createdAt", 0), reverse=True)
    return {"promos": result}

def ensure_promo_banner() -> dict:
    """Return the active manual banner or rotate an automatic top-up promo every two hours."""
    if not FIREBASE_OK: return {"active": False}
    now = int(time.time() * 1000)
    banner_ref = fbdb.reference("meta/promo_banner")
    banner = banner_ref.get() or {}
    code = str(banner.get("code", ""))
    expires_at = int(banner.get("expiresAt", 0) or 0)
    if code and expires_at > now:
        promo = fbdb.reference(f"promos/{code}").get()
        if promo:
            max_uses = int(promo.get("max_uses", 0) or 0)
            used = int(promo.get("used", 0) or 0)
            if max_uses <= 0 or used < max_uses:
                return {"active": True, "code": code, "reward": int(promo.get("reward", 0)),
                        "type": promo.get("type", "topup"), "expiresAt": expires_at,
                        "mode": banner.get("mode", "manual")}
    if code:
        try: fbdb.reference(f"promos/{code}").delete()
        except Exception: log.exception("Failed to expire old banner promo")
    # Auto code has a two-hour lifetime and unlimited activations (max_uses = 0).
    for _ in range(10):
        new_code = random.choice(["BIBIZANA", "KUKURU", "BANANA", "GARAMA", "MIMI", "ZUZU", "TUTURU", "PIPIRI", "SKIBIDI", "KAPIBARA"]) + str(random.randint(10, 999))
        promo_ref = fbdb.reference(f"promos/{new_code}")
        if promo_ref.get(): continue
        new_expiry = now + 2 * 60 * 60 * 1000
        promo_ref.set({"reward": 10, "max_uses": 0, "used": 0, "type": "topup",
                       "case_id": "", "claimed_users": {}, "expiresAt": new_expiry,
                       "createdAt": now, "createdBy": "system", "source": "auto_banner"})
        new_banner = {"mode": "auto", "code": new_code, "expiresAt": new_expiry,
                      "reward": 10, "updatedAt": now}
        banner_ref.set(new_banner)
        return {"active": True, "code": new_code, "reward": 10,
                "type": "topup", "expiresAt": new_expiry, "mode": "auto"}
    log.error("Could not generate a unique automatic banner promo code")
    return {"active": False}

@app.get("/api/promo/banner")
async def api_promo_banner():
    return ensure_promo_banner()

@app.post("/api/admin/banner/set")
async def admin_set_banner(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    try:
        reward = int(body.get("reward_percent", 10))
        duration_minutes = int(body.get("duration_minutes", 120))
        max_uses = int(body.get("max_uses", 100))
    except Exception:
        raise HTTPException(400, "Проверьте числа")
    if not re.match(r"^[A-Z0-9_-]{2,32}$", code): raise HTTPException(400, "Код 2..32 символа")
    if not (1 <= reward <= 1000): raise HTTPException(400, "Бонус 1..1000%")
    if not (1 <= duration_minutes <= 43200): raise HTTPException(400, "Срок 1..43200 минут")
    if not (1 <= max_uses <= MAX_PROMO_USES): raise HTTPException(400, "Активаций 1..1000000")
    old = fbdb.reference("meta/promo_banner").get() or {}
    promo_ref = fbdb.reference(f"promos/{code}")
    existing = promo_ref.get()
    if existing and code != old.get("code"):
        raise HTTPException(400, "Такой промокод уже существует")
    if old.get("code") and old.get("code") != code:
        fbdb.reference(f"promos/{old['code']}").delete()
    now = int(time.time() * 1000)
    expires = now + duration_minutes * 60 * 1000
    promo_ref.set({"reward": reward, "max_uses": max_uses, "used": 0, "type": "topup",
                   "case_id": "", "claimed_users": {}, "expiresAt": expires,
                   "createdAt": now, "createdBy": str(user["id"]), "source": "manual_banner"})
    fbdb.reference("meta/promo_banner").set({"mode": "manual", "code": code,
        "expiresAt": expires, "reward": reward, "updatedAt": now})
    return {"ok": True, "code": code, "expiresAt": expires}

@app.post("/api/admin/banner/auto")
async def admin_set_auto_banner(user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    old = fbdb.reference("meta/promo_banner").get() or {}
    if old.get("code"):
        fbdb.reference(f"promos/{old['code']}").delete()
    fbdb.reference("meta/promo_banner").set({"mode": "auto", "code": "", "expiresAt": 0, "updatedAt": int(time.time() * 1000)})
    banner = ensure_promo_banner()
    return {"ok": True, "banner": banner}

@app.post("/api/admin/promo/delete")
async def admin_delete_promo(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    if not code: raise HTTPException(400, "no code")
    fbdb.reference(f"promos/{code}").delete()
    return {"ok": True}

@app.post("/api/admin/give")
async def admin_give(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    target_id = str(body.get("user_id", "")).strip()
    coins = int(body.get("coins", 0) or 0)
    item_id = body.get("item_id")
    if not target_id: raise HTTPException(400, "Укажите Telegram ID")
    if coins == 0 and not item_id: raise HTTPException(400, "Нечего выдавать")
    if coins < 0: raise HTTPException(400, "Монет < 0")
    if coins > MAX_GIVE_COINS: raise HTTPException(400, f"Макс {MAX_GIVE_COINS}")
    items_dict = get_items_dict()
    if item_id and item_id not in items_dict: raise HTTPException(400, "Неизвестный предмет")
    gave = {"coins": 0, "item": None}
    def upd(d):
        if coins > 0:
            d["balance"] = int(d.get("balance", 0)) + coins
            d["stats"]["totalEarned"] = int(d["stats"].get("totalEarned", 0)) + coins
            gave["coins"] = coins
        if item_id:
            new_item = make_inv_item(items_dict[item_id])
            d.setdefault("inventory", {})[new_item["uid"]] = new_item
            gave["item"] = new_item
        return d
    if not atomic_update(target_id, upd): raise HTTPException(400, "Ошибка")
    return {"ok": True, "gave": gave}

@app.post("/api/admin/reset_cooldowns")
async def admin_reset_cooldowns(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    target_id = str(body.get("user_id", "")).strip()
    if not target_id: raise HTTPException(400, "Укажите user_id")
    def upd(d):
        d["lastFree"] = 0
        d["lastUser"] = 0
        return d
    if not atomic_update(target_id, upd): raise HTTPException(400, "Ошибка")
    return {"ok": True}

@app.post("/api/admin/grant_admin")
async def admin_grant_admin(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    target = str(body.get("user_id", "")).strip()
    if not target: raise HTTPException(400, "user_id")
    fbdb.reference(f"meta/admins/{target}").set(True)
    return {"ok": True}

@app.post("/api/admin/revoke_admin")
async def admin_revoke_admin(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    target = str(body.get("user_id", "")).strip()
    if not target: raise HTTPException(400, "user_id")
    if int(target) in HARDCODED_ADMIN_IDS:
        raise HTTPException(400, "Нельзя снять с хардкод админа")
    fbdb.reference(f"meta/admins/{target}").delete()
    return {"ok": True}

@app.post("/api/admin/poll")
async def admin_create_poll(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    question = str(body.get("question", "")).strip()
    options = body.get("options", [])
    duration_minutes = body.get("duration_minutes")
    if not question or len(question) > 300: raise HTTPException(400, "Вопрос 1..300")
    if not isinstance(options, list) or len(options) < 2 or len(options) > 6:
        raise HTTPException(400, "2..6 вариантов")
    cleaned = [str(o).strip() for o in options]
    for o in cleaned:
        if not o or len(o) > 100: raise HTTPException(400, "Каждый вариант 1..100")
    now = int(time.time() * 1000)
    ends_at = None
    if duration_minutes:
        try: dm = int(duration_minutes)
        except: raise HTTPException(400, "bad duration")
        if dm < 1 or dm > 60 * 24 * 30: raise HTTPException(400, "1..43200 минут")
        ends_at = now + dm * 60 * 1000
    poll = {"id": "poll_" + str(now), "question": question,
            "options": [{"text": o, "votes": 0} for o in cleaned],
            "createdAt": now, "endsAt": ends_at, "createdBy": str(user["id"]), "voters": {}}
    fbdb.reference("meta/poll").set(poll)
    return {"ok": True}

@app.post("/api/admin/poll/end")
async def admin_end_poll(user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    fbdb.reference("meta/poll").delete()
    return {"ok": True}

@app.get("/api/admin/withdrawals")
async def admin_withdrawals(user=Depends(require_admin)):
    if not FIREBASE_OK: return {"requests": []}
    try:
        allr = fbdb.reference("withdraw_requests").get() or {}
        reqs = [r for r in allr.values() if isinstance(r, dict)]
        reqs.sort(key=lambda r: r.get("created_at", 0), reverse=True)
        return {"requests": reqs}
    except Exception: return {"requests": []}

def parse_admin_schedule(body: dict) -> int:
    if body.get("scheduled_local"):
        raw = str(body.get("scheduled_local")).strip().replace("T", " ")
        try: dt = datetime.strptime(raw[:16], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("Europe/Kyiv"))
        except Exception: raise HTTPException(400, "Дата должна быть в формате ГГГГ-ММ-ДД ЧЧ:ММ по Киеву")
        stamp = int(dt.timestamp() * 1000)
    else:
        try: stamp = int(body.get("scheduled_at", 0))
        except Exception: stamp = 0
    if stamp <= int(time.time() * 1000): raise HTTPException(400, "Укажите время в будущем")
    return stamp

@app.post("/api/admin/withdrawal/schedule")
async def admin_withdrawal_schedule(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    rid = str(body.get("id", ""))
    sched_at = parse_admin_schedule(body)
    comment = str(body.get("comment", ""))[:256]
    if not rid: raise HTTPException(400, "no id")
    req_ref = fbdb.reference(f"withdraw_requests/{rid}")
    req = req_ref.get() or {}
    if not req: raise HTTPException(404, "Заявка не найдена")
    changed = req.get("status") == "scheduled" and int(req.get("scheduled_at", 0) or 0) != sched_at
    req_ref.update({"status": "scheduled", "scheduled_at": sched_at, "comment": comment,
                    "reminder_30_sent": False, "reminder_10_sent": False, "reminder_due_sent": False})
    await send_request_notice(str(req.get("user_uid", "")), "withdrawal", sched_at, changed)
    return {"ok": True, "scheduled_at": sched_at}

@app.post("/api/admin/withdrawal/complete")
async def admin_withdrawal_complete(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    rid = str(body.get("id", ""))
    if not rid: raise HTTPException(400, "no id")
    req_ref = fbdb.reference(f"withdraw_requests/{rid}")
    req = req_ref.get() or {}
    if not req: raise HTTPException(404, "Заявка не найдена")
    if req.get("status") == "completed": return {"ok": True, "already_completed": True}
    uid = str(req.get("user_uid", ""))
    def finish(d):
        inv = d.setdefault("inventory", {})
        for it in req.get("items", []):
            item_uid = it.get("uid")
            if item_uid and item_uid in inv and inv[item_uid].get("withdraw_request") == rid:
                del inv[item_uid]
        return d
    if uid and not atomic_update(uid, finish): raise HTTPException(409, "Не удалось завершить вывод")
    req_ref.update({"status": "completed", "completed_at": int(time.time() * 1000)})
    return {"ok": True}

@app.post("/api/admin/withdrawal/cancel")
async def admin_withdrawal_cancel(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    rid = str(body.get("id", ""))
    if not rid: raise HTTPException(400, "no id")
    req_ref = fbdb.reference(f"withdraw_requests/{rid}")
    req = req_ref.get() or {}
    if req.get("user_uid"):
        uid = str(req["user_uid"])
        def release(d):
            inv = d.setdefault("inventory", {})
            for it in req.get("items", []):
                item_uid = it.get("uid")
                if item_uid and item_uid in inv and inv[item_uid].get("withdraw_request") == rid:
                    inv[item_uid].pop("withdraw_request", None)
                    inv[item_uid].pop("withdraw_status", None)
            return d
        atomic_update(uid, release)
    req_ref.update({"status": "cancelled"})
    return {"ok": True}

@app.get("/api/admin/deposits")
async def admin_deposits(user=Depends(require_admin)):
    if not FIREBASE_OK: return {"requests": []}
    try:
        allr = fbdb.reference("deposit_requests").get() or {}
        reqs = [r for r in allr.values() if isinstance(r, dict)]
        reqs.sort(key=lambda r: r.get("created_at", 0), reverse=True)
        return {"requests": reqs}
    except Exception: return {"requests": []}

@app.post("/api/admin/deposit/update")
async def admin_deposit_update(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    rid = str(body.get("id", ""))
    status = str(body.get("status", ""))
    comment = str(body.get("comment", ""))[:256]
    sched_at = parse_admin_schedule(body) if status == "scheduled" else int(body.get("scheduled_at", 0) or 0)
    
    if not rid or status not in ("pending", "approved", "rejected", "scheduled"): 
        raise HTTPException(400, "bad args")
    
    req_ref = fbdb.reference(f"deposit_requests/{rid}")
    req = req_ref.get()
    if not req: raise HTTPException(404, "Заявка не найдена")
    
    if status == "approved" and req.get("status") != "approved":
        target_uid = str(req["user_uid"])
        rows = req.get("items") or [{"item_id": req.get("item_id"), "item_price": req.get("item_price", 0), "quantity": 1}]
        base_value = 0
        item_count = 0
        for row in rows:
            quantity = max(1, min(100, int(row.get("quantity", 1) or 1)))
            # Use the price captured when the user submitted the request.
            item_price = int(row.get("item_price", 0) or 0)
            if item_price <= 0:
                current_item = get_items_dict().get(str(row.get("item_id", "")))
                if not current_item:
                    raise HTTPException(400, f"Предмет {row.get('item_id', '')} не найден")
                item_price = int(current_item.get("price", 0) or 0)
            base_value += item_price * quantity
            item_count += quantity
        if base_value <= 0:
            raise HTTPException(400, "Не удалось рассчитать стоимость пополнения")
        if item_count > 200:
            raise HTTPException(400, "Слишком много предметов в одной заявке")

        promo_code = str(req.get("promo_code") or "").strip().upper()
        promo_reward = 0
        promo_ref = None
        claim_ok = {"ok": False, "reward": 0}
        if promo_code:
            try:
                promo_ref = fbdb.reference(f"promos/{promo_code}")
                now_ms = int(time.time() * 1000)
                def claim(current):
                    if not isinstance(current, dict) or current.get("type") != "deposit":
                        return None
                    exp = int(current.get("expiresAt", 0) or 0)
                    if exp and exp <= now_ms:
                        return None
                    claimed = current.setdefault("claimed_users", {})
                    previous = claimed.get(target_uid)
                    # A retry of the same admin approval must reuse the same claim.
                    if isinstance(previous, dict) and str(previous.get("request_id")) == rid:
                        claim_ok.update({"ok": True, "reward": int(current.get("reward", 0) or 0)})
                        return current
                    if previous:
                        return None
                    mx, used = int(current.get("max_uses", 0) or 0), int(current.get("used", 0) or 0)
                    if mx > 0 and used >= mx:
                        return None
                    reward = int(current.get("reward", 0) or 0)
                    if reward != int(req.get("promo_reward", 0) or 0) or not 1 <= reward <= 1000:
                        return None
                    claimed[target_uid] = {"claimedAt": now_ms, "request_id": rid}
                    current["used"] = used + 1
                    claim_ok.update({"ok": True, "reward": reward})
                    return current
                promo_ref.transaction(claim)
                if claim_ok["ok"]:
                    promo_reward = int(claim_ok["reward"])
                else:
                    log.warning("Deposit promo %s unavailable at approval for request %s; crediting base amount", promo_code, rid)
            except Exception:
                log.exception("Deposit promo claim failed for %s", rid)

        promo_bonus = int(base_value * promo_reward / 100) if promo_reward else 0
        total_coins = base_value + promo_bonus
        applied = {"ok": False, "already": False}
        def credit(d):
            processed = d.setdefault("processed_deposit_requests", {})
            if rid in processed:
                prior = processed.get(rid) or {}
                applied.update({"already": True, "credited": int(prior.get("credited_coins", total_coins)),
                                "base_value": int(prior.get("base_value", base_value)),
                                "promo_reward": int(prior.get("promo_reward_applied", promo_reward))})
                return d
            d["balance"] = int(d.get("balance", 0) or 0) + total_coins
            d["deposit_total_value"] = int(d.get("deposit_total_value", 0) or 0) + base_value
            d.setdefault("stats", {})["totalEarned"] = int(d.setdefault("stats", {}).get("totalEarned", 0) or 0) + total_coins
            d["stats"]["depositCount"] = int(d["stats"].get("depositCount", 0) or 0) + 1
            processed[rid] = {"base_value": base_value, "credited_coins": total_coins,
                              "promo_reward_applied": promo_reward, "created_at": int(time.time() * 1000)}
            applied.update({"ok": True, "credited": total_coins, "base_value": base_value,
                            "promo_reward": promo_reward})
            return d
        update_ok = atomic_update(target_uid, credit)
        if not update_ok or not (applied["ok"] or applied["already"]):
            if promo_ref is not None and claim_ok["ok"]:
                def rollback(current):
                    if not isinstance(current, dict): return current
                    claimed = current.setdefault("claimed_users", {})
                    record = claimed.get(target_uid)
                    if isinstance(record, dict) and str(record.get("request_id")) == rid:
                        claimed.pop(target_uid, None)
                        current["used"] = max(0, int(current.get("used", 0) or 0) - 1)
                    return current
                try: promo_ref.transaction(rollback)
                except Exception: log.exception("Failed to rollback deposit promo claim for %s", rid)
            raise HTTPException(400, "Не удалось начислить монеты на баланс")

        credited = int(applied.get("credited", total_coins))
        used_base_value = int(applied.get("base_value", base_value))
        used_promo_reward = int(applied.get("promo_reward", promo_reward))
        req_ref.update({"converted_to_coins": True, "credited_coins": credited,
                        "base_value": used_base_value, "promo_reward_applied": used_promo_reward,
                        "promo_bonus_coins": max(0, credited - used_base_value),
                        "processed_at": int(time.time() * 1000)})
        if not applied.get("already"):
            apply_tiktoker_deposit_commission(target_uid, used_base_value, rid)
        log_user_activity(target_uid, "deposit_approved", {"request_id": rid, "coins": credited, "base_value": used_base_value})

    update_data = {"status": status, "comment": comment}
    if status == "scheduled":
        update_data.update({"scheduled_at": sched_at, "reminder_30_sent": False,
                            "reminder_10_sent": False, "reminder_due_sent": False})
    req_ref.update(update_data)
    if status == "scheduled":
        changed = req.get("status") == "scheduled" and int(req.get("scheduled_at", 0) or 0) != sched_at
        await send_request_notice(str(req.get("user_uid", "")), "deposit", sched_at, changed)
    elif status in ("approved", "rejected") and bot:
        try:
            label = "пополнения" if status == "approved" else "пополнения отклонена"
            await bot.send_message(int(req.get("user_uid")), f"{'✅' if status == 'approved' else '❌'} <b>Заявка на {label}</b>\n\n" + (f"Начислено: <b>{int(req_ref.get().get('credited_coins', 0))} монет</b>." if status == "approved" and req_ref.get().get("converted_to_coins") else "Статус заявки обновлён."), parse_mode="HTML")
        except Exception: log.exception("Deposit status notification failed")
    return {"ok": True}

@app.post("/api/admin/lists/save")
async def admin_lists_save(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    wd_ids = body.get("withdrawable", [])
    dep_ids = body.get("depositable", [])
    
    if isinstance(wd_ids, list):
        fbdb.reference("meta/withdrawable_items").set({k: True for k in wd_ids})
    if isinstance(dep_ids, list):
        fbdb.reference("meta/depositable_items").set({k: True for k in dep_ids})
        
    return {"ok": True}

@app.get("/api/admin/players")
async def admin_players(user=Depends(require_admin)):
    if not FIREBASE_OK:
        return {"players": [], "count": 0, "firebase_ok": False}
    try:
        users = fbdb.reference("users").get() or {}
        presence = fbdb.reference("presence").get() or {}
        players = []
        for uid, entry in users.items():
            if not isinstance(entry, dict):
                continue
            stats = entry.get("stats") if isinstance(entry.get("stats"), dict) else {}
            inventory = entry.get("inventory") if isinstance(entry.get("inventory"), dict) else {}
            try: balance = int(entry.get("balance", 0) or 0)
            except (TypeError, ValueError): balance = 0
            try: referrals = int(entry.get("referrals", 0) or 0)
            except (TypeError, ValueError): referrals = 0
            try: cases_opened = int(stats.get("casesOpened", 0) or 0)
            except (TypeError, ValueError): cases_opened = 0
            pres = presence.get(str(uid), {}) if isinstance(presence, dict) else {}
            if not isinstance(pres, dict): pres = {}
            try: last_seen = int(pres.get("last_seen", 0) or 0)
            except (TypeError, ValueError): last_seen = 0
            try: ref_earnings = int(entry.get("ref_earnings", 0) or 0)
            except (TypeError, ValueError): ref_earnings = 0
            players.append({
                "uid": str(uid),
                "name": str(entry.get("first_name") or "Игрок")[:64],
                "username": str(entry.get("username") or "")[:40],
                "balance": balance,
                "inventory_count": len(inventory),
                "cases_opened": cases_opened,
                "referrals": referrals,
                "ref_earnings": ref_earnings,
                "is_tiktoker": bool(entry.get("is_tiktoker")),
                "referral_code": str(entry.get("referral_code") or ""),
                "last_seen": last_seen,
                "is_online": bool(pres and last_seen >= int(time.time() * 1000) - 90000),
            })
        players.sort(key=lambda item: (item["last_seen"], item["balance"]), reverse=True)
        return {"players": players, "count": len(players), "firebase_ok": True}
    except Exception:
        log.exception("Could not load full admin players list")
        raise HTTPException(500, "Не удалось загрузить список игроков")


@app.get("/api/admin/tiktokers")
async def admin_tiktokers(user=Depends(require_admin)):
    users = fbdb.reference("users").get() or {} if FIREBASE_OK else {}
    rows = []
    for uid, entry in users.items():
        if isinstance(entry, dict) and entry.get("is_tiktoker"):
            rows.append({"uid": str(uid), "name": str(entry.get("first_name") or "Игрок"), "username": str(entry.get("username") or "")})
    rows.sort(key=lambda x: x["name"].lower())
    return {"tiktokers": rows, "config": tiktok_config()}

@app.post("/api/admin/tiktoker/set")
async def admin_tiktoker_set(request: Request, user=Depends(require_admin)):
    body = await request.json()
    uid = str(body.get("uid", "")).strip()
    enabled = bool(body.get("enabled"))
    if not uid or not get_user_data(uid, strict=True): raise HTTPException(404, "Игрок не найден")
    fbdb.reference(f"users/{uid}/is_tiktoker").set(enabled)
    cfg_ref = fbdb.reference("meta/config/tiktokers")
    cfg = cfg_ref.get() or {}
    cfg["referral_bonus"] = max(0, min(100000, int(body.get("referral_bonus", cfg.get("referral_bonus", 10)) or 0)))
    cfg_ref.set(cfg)
    return {"ok": True, "uid": uid, "enabled": enabled, "config": cfg}

@app.post("/api/admin/tiktoker/config")
async def admin_tiktoker_config(request: Request, user=Depends(require_admin)):
    body = await request.json()
    cfg = {"referral_bonus": max(0, min(100000, int(body.get("referral_bonus", 10) or 0))),
           "deposit_share_enabled": bool(body.get("deposit_share_enabled")),
           "deposit_share_pct": max(0.0, min(100.0, float(body.get("deposit_share_pct", 0) or 0)))}
    fbdb.reference("meta/config/tiktokers").set(cfg)
    return {"ok": True, "config": cfg}

@app.get("/api/admin/referrals")
async def admin_all_referrals(user=Depends(require_admin)):
    users = fbdb.reference("users").get() or {} if FIREBASE_OK else {}
    rows = []
    for owner_uid, owner in users.items():
        if not isinstance(owner, dict): continue
        invitees = []
        for invited_uid, invited in users.items():
            if isinstance(invited, dict) and str(invited.get("invited_by") or "") == str(owner_uid):
                invitees.append({"uid": str(invited_uid), "name": str(invited.get("first_name") or "Игрок"),
                                 "username": str(invited.get("username") or ""), "created_at": int(invited.get("created_at", 0) or 0)})
        if invitees or owner.get("is_tiktoker"):
            rows.append({"uid": str(owner_uid), "name": str(owner.get("first_name") or "Игрок"),
                         "username": str(owner.get("username") or ""), "is_tiktoker": bool(owner.get("is_tiktoker")),
                         "referral_code": str(owner.get("referral_code") or owner_uid),
                         "ref_earnings": int(owner.get("ref_earnings", 0) or 0),
                         "ref_pending_earnings": int(owner.get("ref_pending_earnings", 0) or 0), "invitees": invitees})
    rows.sort(key=lambda x: len(x["invitees"]), reverse=True)
    return {"referrers": rows}

@app.get("/api/admin/player/{target_uid}")
async def admin_player_detail(target_uid: str, user=Depends(require_admin)):
    data = get_user_data(target_uid, strict=True)
    if data is None: raise HTTPException(404, "Игрок не найден")
    inventory = list((data.get("inventory") or {}).values())
    inventory.sort(key=lambda x: int(x.get("price", 0) or 0), reverse=True)
    activity = fbdb.reference(f"user_activity/{target_uid}").get() or {}
    if not isinstance(activity, dict): activity = {}
    history = list(activity.values())
    history.sort(key=lambda x: int(x.get("ts", 0) or 0), reverse=True)
    return {"uid": target_uid, "name": data.get("first_name", "Игрок"), "username": data.get("username", ""),
            "balance": int(data.get("balance", 0) or 0), "inventory": inventory,
            "referrals": int(data.get("referrals", 0) or 0), "is_tiktoker": bool(data.get("is_tiktoker")),
            "invitees": [{"uid": str(k), "name": str(v.get("first_name") or "Игрок"), "username": str(v.get("username") or "")}
                         for k, v in (fbdb.reference("users").get() or {}).items() if isinstance(v, dict) and str(v.get("invited_by") or "") == target_uid],
            "activity": history[:1000]}

@app.get("/api/activity/my")
async def api_my_activity(user=Depends(current_user)):
    uid = str(user["id"])
    path = f"users/{uid}/demo/activity" if DEMO_MODE.get() else f"user_activity/{uid}"
    rows = fbdb.reference(path).get() or {} if FIREBASE_OK else {}
    if not isinstance(rows, dict): rows = {}
    history = list(rows.values())
    history.sort(key=lambda x: int(x.get("ts", 0) or 0), reverse=True)
    return {"activity": history[:15]}

@app.post("/api/demo/grant")
async def api_demo_grant(request: Request, user=Depends(current_user)):
    if not DEMO_MODE.get(): raise HTTPException(403, "Сначала включите демо-режим")
    body = await request.json()
    coins = max(0, min(100000000, int(body.get("coins", 0) or 0)))
    item_id = str(body.get("item_id", ""))
    quantity = max(0, min(100, int(body.get("quantity", 0) or 0)))
    item = get_items_dict().get(item_id) if item_id else None
    if quantity and not item: raise HTTPException(400, "Выберите существующий брейнрот")
    uid = str(user["id"])
    def upd(d):
        d["balance"] = int(d.get("balance", 0) or 0) + coins
        for _ in range(quantity):
            it = make_inv_item(item)
            d.setdefault("inventory", {})[it["uid"]] = it
        d.setdefault("demo_stats", {})["granted_coins"] = int(d.setdefault("demo_stats", {}).get("granted_coins", 0) or 0) + coins
        return d
    if not atomic_update(uid, upd): raise HTTPException(500, "Не удалось выдать демо-награду")
    return {"ok": True, "balance": get_user_data(uid)["balance"], "inventory": get_user_data(uid)["inventory"]}

@app.post("/api/demo/reset")
async def api_demo_reset(user=Depends(current_user)):
    if not DEMO_MODE.get(): raise HTTPException(403, "Сначала включите демо-режим")
    uid = str(user["id"])
    user_ref(uid).set(_default_user())
    return {"ok": True}

@app.get("/api/admin/stats")
async def admin_stats(user=Depends(require_admin)):
    if not FIREBASE_OK:
        return {"firebase_ok": False, "total_users": 0, "total_balance": 0, "total_opened": 0,
                "total_inventory_items": 0, "total_unique_collected": 0, "active_24h": 0,
                "total_referrals": 0, "total_donations": 0, "total_stars": 0,
                "top_by_balance": [], "top_by_opened": [], "recent_drops": [],
                "recent_count_1h": 0, "recent_count_24h": 0, "active_event": None, "active_poll": None}
    try: users = fbdb.reference("users").get() or {}
    except: users = {}
    total_users = total_balance = total_opened = total_inv = total_uniq = 0
    active_24h = total_refs = total_don = total_stars = 0
    user_list = []
    now_ms = int(time.time() * 1000); day_ago = now_ms - 24 * 3600 * 1000
    for uid, u in users.items():
        if not isinstance(u, dict): continue
        total_users += 1
        try: bal = int(u.get("balance", 0) or 0)
        except: bal = 0
        total_balance += bal
        stats = u.get("stats") if isinstance(u.get("stats"), dict) else {}
        try: opened = int(stats.get("casesOpened", 0) or 0)
        except: opened = 0
        total_opened += opened
        uniq = stats.get("uniqueCollected")
        if isinstance(uniq, list): total_uniq += len(uniq)
        try: total_don += int(stats.get("donationsTotal", 0) or 0)
        except: pass
        try: total_stars += int(stats.get("starsSpent", 0) or 0)
        except: pass
        if isinstance(u.get("inventory"), dict): total_inv += len(u["inventory"])
        try: total_refs += int(u.get("referrals", 0) or 0)
        except: pass
        try: lf = int(u.get("lastFree", 0) or 0); lu = int(u.get("lastUser", 0) or 0)
        except: lf = lu = 0
        if max(lf, lu) > day_ago: active_24h += 1
        user_list.append({"uid": str(uid), "balance": bal, "opened": opened})
    top_bal = sorted(user_list, key=lambda x: x["balance"], reverse=True)[:5]
    top_open = sorted(user_list, key=lambda x: x["opened"], reverse=True)[:5]
    try:
        drops = fbdb.reference("drop_feed").get() or {}
        drops_list = list(drops.values()) if isinstance(drops, dict) else []
        def gts(d): return int(d.get("ts", 0)) if isinstance(d, dict) else 0
        recent = sorted(drops_list, key=gts, reverse=True)[:20]
        c1h = sum(1 for d in drops_list if gts(d) > now_ms - 3600 * 1000)
        c24h = sum(1 for d in drops_list if gts(d) > day_ago)
    except: recent = []; c1h = c24h = 0
    ev = get_active_event(); poll = get_active_poll()
    return {"firebase_ok": True, "total_users": total_users, "total_balance": total_balance,
            "total_opened": total_opened, "total_inventory_items": total_inv,
            "total_unique_collected": total_uniq, "active_24h": active_24h,
            "total_referrals": total_refs, "total_donations": total_don, "total_stars": total_stars,
            "top_by_balance": top_bal, "top_by_opened": top_open, "recent_drops": recent,
            "recent_count_1h": c1h, "recent_count_24h": c24h, "active_event": ev,
            "active_poll": {"question": poll.get("question") if poll else None,
                            "endsAt": poll.get("endsAt") if poll else None,
                            "totalVotes": sum(int(o.get("votes", 0)) for o in poll.get("options", [])) if poll else 0} if poll else None}

@app.get("/api/admin/bot/config")
async def admin_bot_config(user=Depends(require_admin)):
    return get_bot_config()

@app.post("/api/admin/bot/config")
async def admin_bot_config_save(request: Request, user=Depends(require_admin)):
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    welcome = str(body.get("welcome_text") or "").strip()[:4096]
    photo = str(body.get("welcome_photo") or "").strip()[:512]
    buttons = body.get("welcome_buttons") or []
    if not welcome: raise HTTPException(400, "Текст приветствия не может быть пустым")
    if not isinstance(buttons, list) or len(buttons) > 20: raise HTTPException(400, "Не более 20 кнопок")
    clean = []
    for b in buttons:
        if not isinstance(b, dict): continue
        label, url = str(b.get("text") or "").strip()[:48], str(b.get("url") or "").strip()[:512]
        kind = "webapp" if b.get("type") == "webapp" else "url"
        if label and url.startswith(("https://", "http://")): clean.append({"text": label, "url": url, "type": kind})
    fbdb.reference("meta/bot_config").set({"welcome_text": welcome, "welcome_photo": photo, "welcome_buttons": clean, "updatedAt": int(time.time()*1000)})
    return {"ok": True}

@app.post("/api/admin/bot/broadcast")
async def admin_bot_broadcast(request: Request, user=Depends(require_admin)):
    if not bot: raise HTTPException(503, "Бот не запущен: проверь BOT_TOKEN")
    if not FIREBASE_OK: raise HTTPException(503)
    body = await request.json()
    message_text = str(body.get("text") or "").strip()[:4096]
    photo = str(body.get("photo") or "").strip()[:512]
    buttons = body.get("buttons") or []
    if not message_text and not photo: raise HTTPException(400, "Добавьте текст или фото")
    keyboard = build_bot_keyboard(buttons if isinstance(buttons, list) else [])
    photo_file = None
    if photo:
        try:
            photo_file = await download_telegram_photo(photo)
        except Exception as exc:
            log.exception("Broadcast photo URL could not be downloaded: %s", photo[:180])
            raise HTTPException(400, f"Не удалось загрузить фото: {str(exc)[:220]}")
    users = fbdb.reference("users").get() or {}
    sent = failed = 0
    for uid in users:
        try:
            if photo_file and len(message_text) <= 1024:
                await bot.send_photo(int(uid), photo=photo_file, caption=message_text, parse_mode="HTML", reply_markup=keyboard)
            elif photo_file:
                await bot.send_photo(int(uid), photo=photo_file)
                if message_text: await bot.send_message(int(uid), message_text, parse_mode="HTML", reply_markup=keyboard, disable_web_page_preview=True)
            else:
                await bot.send_message(int(uid), message_text, parse_mode="HTML", reply_markup=keyboard, disable_web_page_preview=True)
            sent += 1
        except TelegramForbiddenError:
            failed += 1
            log.info("Broadcast skipped uid=%s: user has not started the bot or has blocked it", uid)
        except Exception:
            failed += 1
            log.warning("Broadcast failed for uid=%s", uid, exc_info=True)
        await asyncio.sleep(0.04)
    return {"ok": True, "sent": sent, "failed": failed}

@app.post("/webhook/tg")
async def tg_webhook(request: Request):
    if not bot:
        raise HTTPException(503, "Telegram bot is disabled: BOT_TOKEN is missing")
    try:
        data = await request.json()
    except Exception:
        log.exception("Telegram webhook received invalid JSON")
        raise HTTPException(400, "Invalid JSON")

    update_id = data.get("update_id") if isinstance(data, dict) else None
    update_types = [key for key in data.keys() if key != "update_id"] if isinstance(data, dict) else []
    log.info("Telegram webhook received: update_id=%s types=%s", update_id, update_types)
    try:
        update = types.Update.model_validate(data, context={"bot": bot})
        await dp.feed_update(bot, update)
    except Exception as exc:
        log.exception("Telegram webhook processing failed: update_id=%s", update_id)
        # A non-2xx response makes Telegram retry the update instead of silently losing it.
        raise HTTPException(500, "Telegram update processing failed") from exc
    return {"ok": True}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
