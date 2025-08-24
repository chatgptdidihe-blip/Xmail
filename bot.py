# bot.py
import os, json, time, re, imaplib, email
from email.header import decode_header, make_header

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, ContextTypes

# ===================== CONFIG =====================

# --- Telegram ---
BOT_TOKEN = "7461836713:AAHs9rEeySFRVaAFwZF2gHmXP6ZBkdpIF8g"
TOKEN     = BOT_TOKEN                  # alias for builder
ADMIN_IDS = [7798101905]               # list of admin user IDs (ints)
ADMIN_PIN = "740528"                   # secret PIN to unlock admin controls

# --- IMAP ---
IMAP_HOST = "imap.hostinger.com"
IMAP_USER = "fakemail@india-fix.store"
IMAP_PASS = "Naresh#123@1234"

# --- App ---
POLL_SEC        = 5                    # how often to poll IMAP (seconds)
MAX_PER_MINUTE  = 20                   # (not used here; kept for future)
INBOX_TTL_HOURS = 48                   # (not used here; kept for future)

# --- Lightweight storage (JSON files) ---
STATE_FILE = "xmail_state.json"        # {"last_uid": <int>}
SUBS_FILE  = "xmail_subscribers.json"  # {"subs": [user_ids], "admins": [user_ids_unlocked]}

# ===================== STORAGE UTILS =====================

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return default

def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

state = load_json(STATE_FILE, {"last_uid": 0})
subs  = load_json(SUBS_FILE,  {"subs": [], "admins": []})

# ===================== HELPERS =====================

def mdesc(s: str) -> str:
    """Minimal markdown-safe (strip * and backticks)."""
    return (s or "").replace("*", "").replace("`", "'").strip()

def is_sub(uid: int) -> bool:
    return uid in subs.get("subs", [])

def is_admin(uid: int) -> bool:
    return uid in subs.get("admins", [])

# Noise subjects we don't forward (updates/newsletters/etc.)
NOISE_PATTERNS = [
    r"\bupdate(s)?\b", r"\bnewsletter\b", r"\bno[-\s]?reply\b",
    r"\bpromo\b", r"\bannouncement\b", r"\bwelcome\b"
]

# Any mail that "looks like" OTP/security – we SKIP forwarding
OTP_LIKE_PATTERNS = [
    r"\botp\b", r"\b2fa\b",
    r"\b(one[-\s]?time|verification|login|security)\s+(code|pin)\b",
    r"\bpassword\s+reset\b",
    r"\bconfirm(ation)?\s+code\b",
]

def is_noise_subject(subj: str) -> bool:
    s = (subj or "").lower()
    return any(re.search(p, s) for p in NOISE_PATTERNS)

def looks_like_otp_mail(subj: str, body: str) -> bool:
    s = f"{(subj or '').lower()} || {(body or '').lower()}"
    return any(re.search(p, s) for p in OTP_LIKE_PATTERNS)

def decode_str(x: str) -> str:
    if not x:
        return ""
    try:
        return str(make_header(decode_header(x)))
    except:
        return x

def parse_email(msg_bytes):
    """Return (subject, from, to, body_text) from raw RFC822 bytes."""
    msg = email.message_from_bytes(msg_bytes)
    subj = decode_str(msg.get("Subject"))
    from_ = decode_str(msg.get("From"))
    to_   = decode_str(msg.get("To"))

    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            disp = (part.get("Content-Disposition") or "").lower()
            if ct == "text/plain" and "attachment" not in disp:
                try:
                    body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="replace")
                    break
                except:
                    continue
    else:
        if msg.get_content_type() == "text/plain":
            try:
                body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", errors="replace")
            except:
                body = ""
    return subj, from_, to_, body

# ===================== PUBLIC COMMANDS =====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Optional hero banner (ignore errors quietly)
    try:
        await update.effective_message.bot.send_photo(
            chat_id=update.effective_chat.id,
            photo="https://i.imgur.com/6h6aK9h.jpeg",
            caption="✨ *Xmail — Fast & Secure Fake Mail for Traders* ✨",
            parse_mode="Markdown",
        )
    except Exception:
        pass

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("👤 Admin", url="https://t.me/CryptoJailoR"),
         InlineKeyboardButton("🤖 Support", url="https://t.me/CryptoJailoRContacTBot")]
    ])

    commands_block = (
        "⚡️ */subscribe* — start receiving new mails\n"
        "🚫 */unsubscribe* — stop receiving mails\n"
        "📡 */status* — subscription status\n"
        "ℹ️ */help* — show help"
    )

    txt = (
        "📩 *Welcome to Xmail*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔑 Owner: *@CryptoJailoR*\n\n"
        "🛠 *Available Commands:*\n"
        f"{commands_block}\n\n"
        "📌 *Notes:*\n"
        "• New emails are pushed *here* automatically when you subscribe.\n"
        "• Subjects like *update/updates/newsletter/promo* are skipped.\n"
        "• Security/OTP-like mails are *not forwarded*."
    )
    await update.effective_message.reply_text(txt, parse_mode="Markdown", reply_markup=kb)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = (
        "*Xmail — Help*\n\n"
        "*/subscribe* — receive new mails\n"
        "*/unsubscribe* — stop receiving\n"
        "*/status* — check your status\n"
        "*/help* — this help\n\n"
        "_Admins:_ /admin <PIN>, /addsub <id>, /remsub <id>, /broadcast <text>"
    )
    await update.effective_message.reply_text(txt, parse_mode="Markdown")

async def subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_sub(uid):
        subs["subs"].append(uid)
        save_json(SUBS_FILE, subs)
    await update.effective_message.reply_text("✅ Subscribed. You’ll get new non-OTP mails here.")

async def unsubscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_sub(uid):
        subs["subs"].remove(uid)
        save_json(SUBS_FILE, subs)
        await update.effective_message.reply_text("✅ Unsubscribed.")
    else:
        await update.effective_message.reply_text("You’re not subscribed.")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.effective_message.reply_text(
        f"Subscription: {'ON ✅' if is_sub(uid) else 'OFF ❌'}\nMailbox: `{IMAP_USER}`",
        parse_mode="Markdown"
    )

# ===================== ADMIN COMMANDS =====================

async def admin_unlock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if ADMIN_IDS and uid not in ADMIN_IDS:
        return await update.effective_message.reply_text("Not allowed.")
    if not context.args:
        return await update.effective_message.reply_text("Usage: /admin <PIN>")
    if context.args[0] != ADMIN_PIN:
        return await update.effective_message.reply_text("Wrong PIN.")
    if uid not in subs["admins"]:
        subs["admins"].append(uid)
        save_json(SUBS_FILE, subs)
    await update.effective_message.reply_text("Admin unlocked. Commands: /addsub <id>, /remsub <id>, /broadcast <text>")

async def addsub(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_admin(uid): return
    if not context.args:
        return await update.effective_message.reply_text("Usage: /addsub <user_id>")
    try:
        tid = int(context.args[0])
    except:
        return await update.effective_message.reply_text("Invalid user_id")
    if tid not in subs["subs"]:
        subs["subs"].append(tid)
        save_json(SUBS_FILE, subs)
    await update.effective_message.reply_text(f"Added subscriber: {tid}")

async def remsub(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_admin(uid): return
    if not context.args:
        return await update.effective_message.reply_text("Usage: /remsub <user_id>")
    try:
        tid = int(context.args[0])
    except:
        return await update.effective_message.reply_text("Invalid user_id")
    if tid in subs["subs"]:
        subs["subs"].remove(tid)
        save_json(SUBS_FILE, subs)
    await update.effective_message.reply_text(f"Removed subscriber: {tid}")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_admin(uid): return
    if not context.args:
        return await update.effective_message.reply_text("Usage: /broadcast <message>")
    text = " ".join(context.args)
    sent = 0
    for tid in list(subs.get("subs", [])):
        try:
            await update.effective_message.bot.send_message(chat_id=tid, text=text)
            sent += 1
        except:
            pass
    await update.effective_message.reply_text(f"Sent to {sent} subscribers.")

# ===================== IMAP POLLER (PUSH) =====================

def imap_connect():
    M = imaplib.IMAP4_SSL(IMAP_HOST)
    M.login(IMAP_USER, IMAP_PASS)
    return M

def search_new_uids(M, last_uid: int):
    # Search strictly newer UIDs than last_uid
    crit = f"(UID {max(1, last_uid + 1)}:*)"
    typ, data = M.uid("SEARCH", None, crit)
    if typ != "OK" or not data or not data[0]:
        return []
    try:
        uids = [int(x) for x in data[0].split()]
    except:
        return []
    return [u for u in uids if u > last_uid]

def fetch_uid_rfc822(M, uid: int):
    typ, data = M.uid("FETCH", str(uid), "(RFC822)")
    if typ != "OK" or not data:
        return None
    for part in data:
        if isinstance(part, tuple):
            return part[1]
    return None

async def poll_and_push(context: ContextTypes.DEFAULT_TYPE):
    """Periodically checks IMAP and pushes new non-OTP mails to subscribers."""
    try:
        M = imap_connect()
        try:
            M.select("INBOX")
            last = int(state.get("last_uid", 0) or 0)
            new_uids = search_new_uids(M, last)
            if not new_uids:
                M.logout()
                return

            pushed_last = last
            for uid in new_uids:
                raw = fetch_uid_rfc822(M, uid)
                if not raw:
                    continue
                subj, frm, to_, body = parse_email(raw)

                # Skip noise and OTP/security-like mails
                if is_noise_subject(subj) or looks_like_otp_mail(subj, body):
                    pushed_last = max(pushed_last, uid)
                    continue

                # Push to all subscribers
                msg = (
                    "*New Mail*\n"
                    f"• *Subject:* `{mdesc(subj)}`\n"
                    f"• *From:* `{mdesc(frm)}`\n"
                    f"• *To:* `{mdesc(to_) or mdesc(IMAP_USER)}`"
                )
                for tid in list(subs.get("subs", [])):
                    try:
                        await context.bot.send_message(chat_id=tid, text=msg, parse_mode="Markdown")
                    except:
                        pass

                pushed_last = max(pushed_last, uid)

            # Save last seen UID
            if pushed_last != last:
                state["last_uid"] = pushed_last
                save_json(STATE_FILE, state)

        finally:
            try:
                M.logout()
            except:
                pass

    except Exception:
        # keep the job running even if something fails once
        return

# ===================== MAIN =====================

def main():
    app = Application.builder().token(TOKEN).build()

    # Public commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("subscribe", subscribe))
    app.add_handler(CommandHandler("unsubscribe", unsubscribe))
    app.add_handler(CommandHandler("status", status))

    # Admin commands
    app.add_handler(CommandHandler("admin", admin_unlock))
    app.add_handler(CommandHandler("addsub", addsub))
    app.add_handler(CommandHandler("remsub", remsub))
    app.add_handler(CommandHandler("broadcast", broadcast))

    # IMAP poller
    app.job_queue.run_repeating(poll_and_push, interval=POLL_SEC, first=5)

    app.run_polling()

if __name__ == "__main__":
    main()
