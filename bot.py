import os
import time
import threading
import urllib.parse
import requests
import telebot
from telebot import types

BOT_TOKEN = os.environ.get("9024782426:AAGSI29YQ_nB2QC5-CJXpHwF7GKGaB7m1eg", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing!")

DB_URL = os.environ.get("DB_URL", "https://reche-bingo-default-rtdb.firebaseio.com").rstrip("/")
MINI_APP_URL = os.environ.get("MINI_APP_URL", "https://demeke-bingo.github.io/reche-bingo/").strip()
ADMIN_ID = int(os.environ.get("ADMIN_ID", "7253155766"))
BOT_USERNAME = os.environ.get("BOT_USERNAME", "RecheBingo_bot").lstrip("@").strip()
CHANNEL_URL = os.environ.get("CHANNEL_URL", "https://t.me/RecheBingo").strip()

TELEBIRR_ACC = "0931449126"
CBE_ACC = "1000244697791"
REFERRAL_BONUS = 10

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
user_sessions = {}


def get_full_name(user):
    if not user:
        return "ተጫዋች"
    parts = [p for p in [user.first_name, user.last_name] if p]
    return " ".join(parts) or user.username or str(user.id)


def parse_amount(text):
    if not text:
        return None
    cleaned = text.replace(",", "").replace("ETB", "").replace("ብር", "").strip()
    if not cleaned.isdigit():
        return None
    val = int(cleaned)
    return val if val > 0 else None


def get_user_data(user_id):
    try:
        r = requests.get(f"{DB_URL}/users/{user_id}.json", timeout=5)
        if r.ok and isinstance(r.json(), dict):
            return r.json()
    except Exception as e:
        print("DB read error:", e)
    return {}


def save_user_data(user_id, payload):
    try:
        requests.patch(f"{DB_URL}/users/{user_id}.json", json=payload, timeout=5)
    except Exception as e:
        print("DB write error:", e)


def record_transaction(uid, tx_type, amount, note):
    entry = {
        "type": tx_type,
        "amount": int(amount),
        "note": str(note),
        "time": int(time.time() * 1000),
    }
    try:
        requests.post(f"{DB_URL}/transactions/{uid}.json", json=entry, timeout=5)
    except Exception as e:
        print("Transaction log error:", e)


def get_recent_transactions(uid, limit=10):
    try:
        r = requests.get(f"{DB_URL}/transactions/{uid}.json", timeout=5)
        if r.ok and isinstance(r.json(), dict):
            items = list(r.json().values())
            items.sort(key=lambda x: x.get("time", 0), reverse=True)
            return items[:limit]
    except Exception as e:
        print("Fetch transactions error:", e)
    return []


def register_user(user, referrer_id=None):
    uid = int(user.id)
    full_name = get_full_name(user)
    existing = get_user_data(uid)
    is_new = "balance" not in existing

    if is_new:
        payload = {
            "id": uid,
            "name": full_name,
            "username": user.username or "",
            "balance": 0,
            "invitedBy": referrer_id if referrer_id and referrer_id != uid else None,
            "createdAt": int(time.time() * 1000),
        }
        save_user_data(uid, payload)
        existing = payload

        if referrer_id and referrer_id != uid:
            ref_data = get_user_data(referrer_id)
            if "balance" in ref_data:
                new_ref_bal = int(ref_data.get("balance", 0)) + REFERRAL_BONUS
                save_user_data(referrer_id, {"balance": new_ref_bal})
                record_transaction(referrer_id, "Referral Bonus", REFERRAL_BONUS, f"Invited {uid}")
                try:
                    bot.send_message(
                        referrer_id,
                        f"🎉 አዲስ ተጫዋች ({full_name}) በግብዣ ሊንክዎ ተመዝግቧል!\n"
                        f"ቦነስ፦ <b>+{REFERRAL_BONUS:,} ETB</b> | አዲስ ሂሳብ፦ <b>{new_ref_bal:,} ETB</b>",
                    )
                except Exception:
                    pass
    else:
        save_user_data(uid, {"name": full_name, "username": user.username or ""})

    return existing, is_new


def watch_firebase_requests():
    while True:
        try:
            r_dep = requests.get(f"{DB_URL}/deposits.json", timeout=6)
            if r_dep.ok and isinstance(r_dep.json(), dict):
                for uid_key, items in r_dep.json().items():
                    if not isinstance(items, dict):
                        continue
                    for push_id, item in items.items():
                        if not isinstance(item, dict):
                            continue
                        if not item.get("notified") and item.get("status", "pending") == "pending":
                            u_id = item.get("userId", uid_key)
                            u_name = item.get("name", "ተጫዋች")
                            amt = item.get("amount", 0)
                            method = item.get("method", "N/A")
                            tx_info = item.get("tx") or item.get("account") or item.get("phone") or "N/A"
                            try:
                                bot.send_message(
                                    ADMIN_ID,
                                    f"📥 <b>አዲስ የገቢ ጥያቄ (Mini App Deposit)</b>\n"
                                    f"• ተጫዋች፦ {u_name} (<code>{u_id}</code>)\n"
                                    f"• ዘዴ፦ <b>{method}</b>\n"
                                    f"• መጠን፦ <b>{amt} ETB</b>\n"
                                    f"• መረጃ / TX፦ <code>{tx_info}</code>\n\n"
                                    f"ለማጽደቅ፦ <code>/add {u_id} {amt}</code>",
                                )
                                requests.patch(
                                    f"{DB_URL}/deposits/{uid_key}/{push_id}.json",
                                    json={"notified": True},
                                    timeout=5,
                                )
                            except Exception as e:
                                print("Notify deposit error:", e)

            r_wd = requests.get(f"{DB_URL}/withdrawals.json", timeout=6)
            if r_wd.ok and isinstance(r_wd.json(), dict):
                for uid_key, items in r_wd.json().items():
                    if not isinstance(items, dict):
                        continue
                    for push_id, item in items.items():
                        if not isinstance(item, dict):
                            continue
                        if not item.get("notified") and item.get("status", "pending") == "pending":
                            u_id = item.get("userId", uid_key)
                            u_name = item.get("name", "ተጫዋች")
                            amt = item.get("amount", 0)
                            method = item.get("method", "N/A")
                            acc = item.get("account") or item.get("phone") or "N/A"
                            rem = item.get("remainingBalance", "")
                            try:
                                bot.send_message(
                                    ADMIN_ID,
                                    f"📤 <b>አዲስ የወጪ ጥያቄ (Mini App Withdraw)</b>\n"
                                    f"• ተጫዋች፦ {u_name} (<code>{u_id}</code>)\n"
                                    f"• ዘዴ፦ <b>{method}</b>\n"
                                    f"• መጠን፦ <b>{amt} ETB</b>\n"
                                    f"• መቀበያ አካውንት፦ <code>{acc}</code>\n"
                                    f"• ቀሪ ሂሳብ፦ <b>{rem} ETB</b>",
                                )
                                requests.patch(
                                    f"{DB_URL}/withdrawals/{uid_key}/{push_id}.json",
                                    json={"notified": True},
                                    timeout=5,
                                )
                            except Exception as e:
                                print("Notify withdraw error:", e)
        except Exception as e:
            print("Firebase watcher error:", e)

        time.sleep(5)


def configure_bot_menu_commands():
    commands = [
        types.BotCommand("start", "Start bot"),
        types.BotCommand("play", "Start playing bingo"),
        types.BotCommand("deposit", "Add balance to wallet"),
        types.BotCommand("check_balance", "Check my balance"),
        types.BotCommand("register", "Register to Reche bingo"),
        types.BotCommand("withdraw", "Withdraw balance"),
        types.BotCommand("transfer", "Transfer funds to other users"),
        types.BotCommand("transaction", "Get the recent 10 transaction"),
        types.BotCommand("help", "Get support"),
        types.BotCommand("contact", "Contact Reche bingo"),
    ]
    try:
        bot.set_my_commands(commands)
    except Exception as e:
        print("set_my_commands error:", e)


def main_menu_keyboard(uid):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)

    if MINI_APP_URL.startswith("https://"):
        kb.row(types.KeyboardButton("🎮 Play Bingo", web_app=types.WebAppInfo(url=MINI_APP_URL)))
    else:
        kb.row(types.KeyboardButton("🎮 Play Bingo"))

    kb.row(
        types.KeyboardButton("💰 Deposit"),
        types.KeyboardButton("🏧 Withdraw"),
    )
    kb.row(types.KeyboardButton("💳 Check Balance"))
    kb.row(
        types.KeyboardButton("📣 Invite"),
        types.KeyboardButton("📘 How To Play"),
    )
    kb.row(
        types.KeyboardButton("☎️ Contact Us"),
        types.KeyboardButton("👥 Join Us"),
    )
    kb.row(types.KeyboardButton("🎁 Transfer"))

    if uid == ADMIN_ID:
        kb.row(types.KeyboardButton("🛡️ Admin Help"))

    return kb


def amount_selector_keyboard():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(
        types.KeyboardButton("100"),
        types.KeyboardButton("200"),
        types.KeyboardButton("500"),
    )
    kb.row(
        types.KeyboardButton("1,000"),
        types.KeyboardButton("2,500"),
        types.KeyboardButton("5,000"),
    )
    kb.row(types.KeyboardButton("< Menu"))
    return kb


def payment_method_keyboard():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(
        types.KeyboardButton("Telebirr"),
        types.KeyboardButton("CBE"),
    )
    kb.row(types.KeyboardButton("< Menu"))
    return kb


def back_menu_keyboard():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(types.KeyboardButton("< Menu"))
    return kb


def send_main_menu(chat_id, uid, text=None):
    user_sessions.pop(uid, None)
    data = get_user_data(uid)
    bal = int(data.get("balance", 0))
    msg = text or (
        f"🎲 <b>Reche Bingo</b>\n"
        f"ቀሪ ሂሳብ፦ <b>{bal:,} ETB</b>\n\n"
        f"ከታች ካሉት አዝራሮች ይምረጡ፦"
    )
    bot.send_message(chat_id, msg, reply_markup=main_menu_keyboard(uid))


def trigger_play(message):
    uid = message.from_user.id
    register_user(message.from_user)
    if MINI_APP_URL.startswith("https://"):
        inline_kb = types.InlineKeyboardMarkup()
        inline_kb.add(types.InlineKeyboardButton("🎮 Open Bingo Mini App", web_app=types.WebAppInfo(url=MINI_APP_URL)))
        bot.send_message(
            message.chat.id,
            "🎲 <b>Start playing bingo</b>\nጨዋታውን ለመጀመር ከታች ያለውን አዝራር ይንኩ፦",
            reply_markup=inline_kb,
        )
    else:
        bot.send_message(
            message.chat.id,
            f"🎲 <b>Start playing bingo</b>\nሊንክ፦ {MINI_APP_URL}",
            reply_markup=main_menu_keyboard(uid),
        )


def trigger_check_balance(message):
    uid = message.from_user.id
    data, _ = register_user(message.from_user)
    bal = int(data.get("balance", 0))
    bot.send_message(
        message.chat.id,
        f"💳 <b>Check my balance</b>\nቀሪ ሂሳብ፦ <b>{bal:,} ETB</b>\nID፦ <code>{uid}</code>",
        reply_markup=main_menu_keyboard(uid),
    )


def trigger_register(message):
    uid = message.from_user.id
    data, is_new = register_user(message.from_user)
    bal = int(data.get("balance", 0))
    status_txt = "✅ በReche Bingo በአዲስ ተመዝግበዋል!" if is_new else "✅ ቀድሞ በReche Bingo ተመዝግበዋል።"
    bot.send_message(
        message.chat.id,
        f"{status_txt}\nስም፦ <b>{get_full_name(message.from_user)}</b>\nID፦ <code>{uid}</code>\nቀሪ ሂሳብ፦ <b>{bal:,} ETB</b>",
        reply_markup=main_menu_keyboard(uid),
    )


def trigger_deposit_start(message):
    uid = message.from_user.id
    register_user(message.from_user)
    user_sessions[uid] = {"step": "deposit_amount"}
    bot.send_message(
        message.chat.id,
        "💰 <b>Add balance to wallet (Deposit)</b>\n\n"
        "Choose an amount, or type one (50–500,000 ETB).",
        reply_markup=amount_selector_keyboard(),
    )


def trigger_withdraw_start(message):
    uid = message.from_user.id
    data, _ = register_user(message.from_user)
    bal = int(data.get("balance", 0))
    user_sessions[uid] = {"step": "withdraw_amount"}
    bot.send_message(
        message.chat.id,
        f"🏧 <b>Withdraw balance</b>\n"
        f"ቀሪ ሂሳብ፦ <b>{bal:,} ETB</b>\n\n"
        f"Choose an amount, or type one (50–500,000 ETB).",
        reply_markup=amount_selector_keyboard(),
    )


def trigger_transfer_start(message):
    uid = message.from_user.id
    data, _ = register_user(message.from_user)
    bal = int(data.get("balance", 0))
    user_sessions[uid] = {"step": "transfer_target"}
    bot.send_message(
        message.chat.id,
        f"🎁 <b>Transfer funds to other users</b>\nቀሪ ሂሳብዎ፦ <b>{bal:,} ETB</b>\n\n"
        f"ብር የሚልኩለትን ተጫዋች <b>Telegram ID</b> ይላኩ፦",
        reply_markup=back_menu_keyboard(),
    )


def trigger_transactions(message):
    uid = message.from_user.id
    txs = get_recent_transactions(uid, limit=10)
    if not txs:
        bot.send_message(
            message.chat.id,
            "📜 <b>Recent 10 Transactions</b>\nምንም የተመዘገበ ግብይት አልተገኘም።",
            reply_markup=main_menu_keyboard(uid),
        )
        return
    lines = ["📜 <b>Recent 10 Transactions</b>"]
    for idx, item in enumerate(txs, start=1):
        t_type = item.get("type", "Txn")
        t_amt = int(item.get("amount", 0))
        t_note = item.get("note", "")
        lines.append(f"{idx}. <b>{t_type}</b> — <b>{t_amt:,} ETB</b> ({t_note})")
    bot.send_message(message.chat.id, "\n".join(lines), reply_markup=main_menu_keyboard(uid))


def trigger_help(message):
    uid = message.from_user.id
    bot.send_message(
        message.chat.id,
        "📘 <b>Get Support / How To Play</b>\n"
        "• 1 ካርቴላ = <b>10 ETB</b> (በአንድ ዙር እስከ <b>2 ካርቴላ</b> መምረጥ ይቻላል)\n"
        "• ካርቴላ ለመምረጥ <b>20 ሰከንድ</b> ይሰጣል፣ ከዚያ ሲስተሙ በራሱ ቁጥር ይጠራል\n"
        "• አግድም፣ ቋሚ ወይም ሰያፍ መስመር ሲሟላ ጨዋታው በራሱ ዘግቶ <b>50% ሽልማት</b> ይሰጣል",
        reply_markup=main_menu_keyboard(uid),
    )


def trigger_contact(message):
    uid = message.from_user.id
    bot.send_message(
        message.chat.id,
        f"☎️ <b>Contact Reche Bingo</b>\n"
        f"• Telebirr፦ <code>{TELEBIRR_ACC}</code>\n"
        f"• CBE፦ <code>{CBE_ACC}</code>\n"
        f"• Channel፦ {CHANNEL_URL}\n"
        f"• Admin ID፦ <code>{ADMIN_ID}</code>",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(commands=["start"])
def handle_start(message):
    uid = message.from_user.id
    user_sessions.pop(uid, None)
    full_name = get_full_name(message.from_user)

    referrer_id = None
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and parts[1].strip().isdigit():
        referrer_id = int(parts[1].strip())

    bal = 0
    try:
        data, _ = register_user(message.from_user, referrer_id=referrer_id)
        bal = int(data.get("balance", 0))
    except Exception as e:
        print("Start register error:", e)

    bot.send_message(
        message.chat.id,
        f"🎲 እንኳን ወደ <b>Reche Bingo</b> በደህና መጡ፣ <b>{full_name}</b>!\n"
        f"ቀሪ ሂሳብዎ፦ <b>{bal:,} ETB</b>\n\n"
        f"ለመጫወት <b>🎮 Play Bingo</b> ይንኩ።",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(commands=["play"])
def handle_cmd_play(message):
    trigger_play(message)


@bot.message_handler(commands=["deposit"])
def handle_cmd_deposit(message):
    trigger_deposit_start(message)


@bot.message_handler(commands=["check_balance"])
def handle_cmd_check_balance(message):
    trigger_check_balance(message)


@bot.message_handler(commands=["register"])
def handle_cmd_register(message):
    trigger_register(message)


@bot.message_handler(commands=["withdraw"])
def handle_cmd_withdraw(message):
    trigger_withdraw_start(message)


@bot.message_handler(commands=["transfer"])
def handle_cmd_transfer(message):
    trigger_transfer_start(message)


@bot.message_handler(commands=["transaction"])
def handle_cmd_transaction(message):
    trigger_transactions(message)


@bot.message_handler(commands=["help"])
def handle_cmd_help(message):
    trigger_help(message)


@bot.message_handler(commands=["contact"])
def handle_cmd_contact(message):
    trigger_contact(message)


@bot.message_handler(commands=["add"])
def handle_admin_add(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split()
    if len(parts) < 3 or not parts[1].isdigit():
        bot.reply_to(message, "አጠቃቀም፦ <code>/add USER_ID AMOUNT</code>")
        return
    target_uid = int(parts[1])
    amt = parse_amount(parts[2])
    if amt is None:
        bot.reply_to(message, "ትክክለኛ የብር መጠን ያስገቡ።")
        return

    target_data = get_user_data(target_uid)
    old_bal = int(target_data.get("balance", 0))
    new_bal = old_bal + amt
    save_user_data(target_uid, {"balance": new_bal})
    record_transaction(target_uid, "Deposit Approved", amt, "Admin /add")

    bot.reply_to(
        message,
        f"✅ ለ <code>{target_uid}</code> <b>+{amt:,} ETB</b> ተጨምሯል።\nአዲስ ሂሳብ፦ <b>{new_bal:,} ETB</b>",
    )
    try:
        bot.send_message(
            target_uid,
            f"✅ የገቢ ክፍያዎ ተረጋግጧል! <b>+{amt:,} ETB</b> ወደ ሂሳብዎ ገብቷል።\nአዲስ ሂሳብ፦ <b>{new_bal:,} ETB</b>",
        )
    except Exception:
        pass


@bot.message_handler(commands=["set"])
def handle_admin_set(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split()
    if len(parts) < 3 or not parts[1].isdigit():
        bot.reply_to(message, "አጠቃቀም፦ <code>/set USER_ID AMOUNT</code>")
        return
    target_uid = int(parts[1])
    cleaned = parts[2].replace(",", "").strip()
    if not cleaned.isdigit():
        bot.reply_to(message, "ትክክለኛ የብር መጠን ያስገቡ።")
        return
    new_bal = int(cleaned)
    save_user_data(target_uid, {"balance": new_bal})
    record_transaction(target_uid, "Balance Set", new_bal, "Admin /set")
    bot.reply_to(message, f"✅ የ <code>{target_uid}</code> ሂሳብ ወደ <b>{new_bal:,} ETB</b> ተስተካክሏል።")


@bot.message_handler(func=lambda m: m.text == "< Menu")
def handle_back_menu(message):
    send_main_menu(message.chat.id, message.from_user.id)


@bot.message_handler(func=lambda m: m.text == "💳 Check Balance")
def handle_balance_btn(message):
    trigger_check_balance(message)


@bot.message_handler(func=lambda m: m.text == "📣 Invite")
def handle_invite_btn(message):
    uid = message.from_user.id
    invite_link = f"https://t.me/{BOT_USERNAME}?start={uid}"
    share_text = f"🎲 ኑ Reche Bingo እንጫወት! በዚህ ሊንክ ይግቡ፦ {invite_link}"
    encoded_url = urllib.parse.quote(invite_link, safe="")
    encoded_text = urllib.parse.quote(share_text, safe="")
    quick_share_url = f"https://t.me/share/url?url={encoded_url}&text={encoded_text}"

    bot.send_message(
        message.chat.id,
        f"📣 <b>Invite Friends</b>\n\n"
        f"ሊንኩን ኮፒ አድርገው ለጓደኞችዎ በስልክ (Telegram, WhatsApp, SMS) ያጋሩ፦\n"
        f"<code>{invite_link}</code>\n\n"
        f"በቀጥታ በTelegram ለመላክ፦\n"
        f"<a href=\"{quick_share_url}\">📤 Share Link on Telegram</a>",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(func=lambda m: m.text == "📘 How To Play")
def handle_how_to_play_btn(message):
    trigger_help(message)


@bot.message_handler(func=lambda m: m.text == "☎️ Contact Us")
def handle_contact_us_btn(message):
    trigger_contact(message)


@bot.message_handler(func=lambda m: m.text == "👥 Join Us")
def handle_join_us_btn(message):
    uid = message.from_user.id
    bot.send_message(
        message.chat.id,
        f"👥 <b>Join Us</b>\nየጨዋታ ማስታወቂያዎችን ለማግኘት ይቀላቀሉ፦\n{CHANNEL_URL}",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(func=lambda m: m.text == "🎁 Transfer")
def handle_transfer_btn(message):
    trigger_transfer_start(message)


@bot.message_handler(func=lambda m: m.text == "🛡️ Admin Help" and m.from_user.id == ADMIN_ID)
def handle_admin_help_btn(message):
    bot.send_message(
        message.chat.id,
        "🛡️ <b>የአድሚን ትዕዛዞች</b>\n"
        "• Balance ለመጨመር፦ <code>/add USER_ID AMOUNT</code>\n"
        "• Balance ለማስተካከል፦ <code>/set USER_ID AMOUNT</code>",
        reply_markup=main_menu_keyboard(message.from_user.id),
    )


@bot.message_handler(func=lambda m: m.text == "💰 Deposit")
def handle_deposit_btn(message):
    trigger_deposit_start(message)


@bot.message_handler(func=lambda m: m.text == "🏧 Withdraw")
def handle_withdraw_btn(message):
    trigger_withdraw_start(message)


@bot.message_handler(func=lambda m: True)
def handle_session_or_fallback(message):
    uid = message.from_user.id
    text = (message.text or "").strip()
    session = user_sessions.get(uid)

    if not session:
        register_user(message.from_user)
        send_main_menu(message.chat.id, uid)
        return

    step = session.get("step")

    if step == "transfer_target":
        if not text.isdigit() or int(text) == uid:
            bot.send_message(message.chat.id, "❌ ትክክለኛ የተቀባይ Telegram ID ያስገቡ።", reply_markup=back_menu_keyboard())
            return
        session["target_uid"] = int(text)
        session["step"] = "transfer_amount"
        bot.send_message(
            message.chat.id,
            f"🎁 ወደ <code>{text}</code> የሚተላለፈውን የብር መጠን (ETB) ይጻፉ፦",
            reply_markup=back_menu_keyboard(),
        )
        return

    if step == "transfer_amount":
        amt = parse_amount(text)
        if amt is None:
            bot.send_message(message.chat.id, "❌ ትክክለኛ የብር መጠን ያስገቡ።", reply_markup=back_menu_keyboard())
            return
        sender_data = get_user_data(uid)
        sender_bal = int(sender_data.get("balance", 0))
        if amt > sender_bal:
            bot.send_message(
                message.chat.id,
                f"❌ ቀሪ ሂሳብዎ (<b>{sender_bal:,} ETB</b>) በቂ አይደለም።",
                reply_markup=back_menu_keyboard(),
            )
            return
        target_uid = session.get("target_uid")
        target_data = get_user_data(target_uid)
        target_bal = int(target_data.get("balance", 0))

        new_sender_bal = max(0, sender_bal - amt)
        new_target_bal = target_bal + amt
        save_user_data(uid, {"balance": new_sender_bal})
        save_user_data(target_uid, {"balance": new_target_bal})
        record_transaction(uid, "Transfer Out", amt, f"To {target_uid}")
        record_transaction(target_uid, "Transfer In", amt, f"From {uid}")

        try:
            bot.send_message(
                target_uid,
                f"🎁 ከ <code>{uid}</code> <b>+{amt:,} ETB</b> ተልኮልዎታል።\nአዲስ ሂሳብ፦ <b>{new_target_bal:,} ETB</b>",
            )
        except Exception:
            pass

        send_main_menu(
            message.chat.id,
            uid,
            f"✅ <b>{amt:,} ETB</b> ወደ <code>{target_uid}</code> ተላልፏል።\nአዲስ ቀሪ ሂሳብዎ፦ <b>{new_sender_bal:,} ETB</b>",
        )
        return

    if step == "deposit_amount":
        amt = parse_amount(text)
        if amt is None or amt < 50 or amt > 500000:
            bot.send_message(
                message.chat.id,
                "❌ እባክዎ ከ <b>50 – 500,000 ETB</b> መካከል የሆነ መጠን ይምረጡ ወይም ይጻፉ።",
                reply_markup=amount_selector_keyboard(),
            )
            return
        session["amount"] = amt
        session["step"] = "deposit_method"
        bot.send_message(
            message.chat.id,
            f"💰 የተመረጠ የገቢ መጠን፦ <b>{amt:,} ETB</b>\n\n"
            f"የመክፈያ ዘዴ ይምረጡ (<b>Telebirr</b> ወይም <b>CBE</b>)፦",
            reply_markup=payment_method_keyboard(),
        )
        return

    if step == "deposit_method":
        method_norm = text.strip().upper()
        if method_norm == "TELEBIRR":
            method = "Telebirr"
            acc = TELEBIRR_ACC
        elif method_norm == "CBE":
            method = "CBE"
            acc = CBE_ACC
        else:
            bot.send_message(
                message.chat.id,
                "❌ እባክዎ ከታች <b>Telebirr</b> ወይም <b>CBE</b> ይምረጡ።",
                reply_markup=payment_method_keyboard(),
            )
            return

        amt = session.get("amount", 0)
        session["method"] = method
        session["step"] = "deposit_tx"
        bot.send_message(
            message.chat.id,
            f"💰 ዘዴ፦ <b>{method}</b> | መጠን፦ <b>{amt:,} ETB</b>\n\n"
            f"እባክዎ <b>{amt:,} ETB</b> ወደዚህ አካውንት ያስገቡ፦\n"
            f"<code>{acc}</code>\n\n"
            f"ከዚያ <b>Transaction ID</b> ይላኩ፦",
            reply_markup=back_menu_keyboard(),
        )
        return

    if step == "deposit_tx":
        if not text:
            bot.send_message(message.chat.id, "እባክዎ ትክክለኛ Transaction ID ይላኩ።", reply_markup=back_menu_keyboard())
            return
        amt = session.get("amount", 0)
        method = session.get("method", "N/A")
        full_name = get_full_name(message.from_user)
        record = {
            "userId": uid,
            "name": full_name,
            "method": method,
            "amount": amt,
            "tx": text,
            "time": int(time.time() * 1000),
            "status": "pending",
            "notified": True,
        }
        try:
            requests.post(f"{DB_URL}/deposits/{uid}.json", json=record, timeout=5)
        except Exception as e:
            print("Deposit post error:", e)
        record_transaction(uid, "Deposit Req", amt, f"{method} TX: {text}")

        try:
            bot.send_message(
                ADMIN_ID,
                f"📥 <b>አዲስ የገቢ ጥያቄ (Deposit)</b>\n"
                f"• ተጫዋች፦ {full_name} (<code>{uid}</code>)\n"
                f"• ዘዴ፦ <b>{method}</b>\n"
                f"• መጠን፦ <b>{amt:,} ETB</b>\n"
                f"• Transaction ID፦ <code>{text}</code>\n\n"
                f"ለማጽደቅ፦ <code>/add {uid} {amt}</code>",
            )
        except Exception as e:
            print("Admin notify error:", e)

        send_main_menu(
            message.chat.id,
            uid,
            f"✅ የ <b>{amt:,} ETB</b> ({method}) ገቢ ጥያቄዎ (TX: <code>{text}</code>) ተልኳል። አድሚኑ ሲያረጋግጥ ወደ ሂሳብዎ ይገባል።",
        )
        return

    if step == "withdraw_amount":
        amt = parse_amount(text)
        if amt is None or amt < 50 or amt > 500000:
            bot.send_message(
                message.chat.id,
                "❌ እባክዎ ከ <b>50 – 500,000 ETB</b> መካከል የሆነ የወጪ መጠን ይምረጡ ወይም ይጻፉ።",
                reply_markup=amount_selector_keyboard(),
            )
            return
        data = get_user_data(uid)
        bal = int(data.get("balance", 0))
        if amt > bal:
            bot.send_message(
                message.chat.id,
                f"❌ ቀሪ ሂሳብዎ (<b>{bal:,} ETB</b>) ከወጪ መጠኑ (<b>{amt:,} ETB</b>) ያንሳል።\n"
                f"ሌላ መጠን ይምረጡ ወይም ይጻፉ፦",
                reply_markup=amount_selector_keyboard(),
            )
            return
        session["amount"] = amt
        session["step"] = "withdraw_method"
        bot.send_message(
            message.chat.id,
            f"🏧 የተመረጠ የወጪ መጠን፦ <b>{amt:,} ETB</b>\n\n"
            f"የመቀበያ ዘዴ ይምረጡ (<b>Telebirr</b> ወይም <b>CBE</b>)፦",
            reply_markup=payment_method_keyboard(),
        )
        return

    if step == "withdraw_method":
        method_norm = text.strip().upper()
        if method_norm == "TELEBIRR":
            method = "Telebirr"
            prompt_txt = "እባክዎ የሚቀበሉበትን <b>Telebirr ስልክ ቁጥር</b> ይላኩ፦"
        elif method_norm == "CBE":
            method = "CBE"
            prompt_txt = "እባክዎ የሚቀበሉበትን <b>CBE አካውንት ቁጥር</b> ይላኩ፦"
        else:
            bot.send_message(
                message.chat.id,
                "❌ እባክዎ ከታች <b>Telebirr</b> ወይም <b>CBE</b> ይምረጡ።",
                reply_markup=payment_method_keyboard(),
            )
            return

        amt = session.get("amount", 0)
        session["method"] = method
        session["step"] = "withdraw_account"
        bot.send_message(
            message.chat.id,
            f"🏧 ዘዴ፦ <b>{method}</b> | መጠን፦ <b>{amt:,} ETB</b>\n\n{prompt_txt}",
            reply_markup=back_menu_keyboard(),
        )
        return

    if step == "withdraw_account":
        if not text:
            bot.send_message(message.chat.id, "እባክዎ ስልክ ወይም CBE አካውንት ይላኩ።", reply_markup=back_menu_keyboard())
            return
        amt = session.get("amount", 0)
        method = session.get("method", "N/A")
        data = get_user_data(uid)
        old_bal = int(data.get("balance", 0))
        if amt > old_bal:
            send_main_menu(message.chat.id, uid, f"❌ ቀሪ ሂሳብዎ (<b>{old_bal:,} ETB</b>) በቂ አይደለም።")
            return
        new_bal = max(0, old_bal - amt)
        save_user_data(uid, {"balance": new_bal})

        full_name = get_full_name(message.from_user)
        record = {
            "userId": uid,
            "name": full_name,
            "method": method,
            "amount": amt,
            "account": text,
            "remainingBalance": new_bal,
            "time": int(time.time() * 1000),
            "status": "pending",
            "notified": True,
        }
        try:
            requests.post(f"{DB_URL}/withdrawals/{uid}.json", json=record, timeout=5)
        except Exception as e:
            print("Withdraw post error:", e)
        record_transaction(uid, "Withdraw", amt, f"{method} Acc: {text}")

        try:
            bot.send_message(
                ADMIN_ID,
                f"📤 <b>አዲስ የወጪ ጥያቄ (Withdraw)</b>\n"
                f"• ተጫዋች፦ {full_name} (<code>{uid}</code>)\n"
                f"• ዘዴ፦ <b>{method}</b>\n"
                f"• መጠን፦ <b>{amt:,} ETB</b>\n"
                f"• መቀበያ አካውንት፦ <code>{text}</code>\n"
                f"• ቀሪ ሂሳብ፦ <b>{new_bal:,} ETB</b>",
            )
        except Exception as e:
            print("Admin notify error:", e)

        send_main_menu(
            message.chat.id,
            uid,
            f"✅ የ <b>{amt:,} ETB</b> ({method}) ወጪ ጥያቄዎ ተመዝግቧል።\n"
            f"መቀበያ፦ <code>{text}</code>\n"
            f"አዲስ ቀሪ ሂሳብ፦ <b>{new_bal:,} ETB</b>",
        )


if __name__ == "__main__":
    print("Reche Bingo bot started...")
    configure_bot_menu_commands()
    threading.Thread(target=watch_firebase_requests, daemon=True).start()
    try:
        bot.remove_webhook()
    except Exception:
        pass
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
