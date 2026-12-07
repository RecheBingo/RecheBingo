import os
import time
import requests
import telebot
from telebot import types

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing!")

DB_URL = os.environ.get("DB_URL", "https://reche-bingo-default-rtdb.firebaseio.com").rstrip("/")
MINI_APP_URL = os.environ.get("MINI_APP_URL", "https://demeke-bingo.github.io/reche-bingo/").strip()
ADMIN_ID = int(os.environ.get("ADMIN_ID", "7253155766"))
BOT_USERNAME = os.environ.get("BOT_USERNAME", "RecheBingoBot").lstrip("@").strip()

TELEBIRR_ACC = "0931449126"
CBE_ACC = "1000244697791"
CHANNEL_URL = os.environ.get("CHANNEL_URL", "https://t.me/RecheBingo").strip()
QUICK_AMOUNTS = ["100", "200", "500", "1,000", "2,500", "5,000"]

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# user_id -> {"step": ..., "amount": int}
user_sessions = {}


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
        r = requests.get(f"{DB_URL}/users/{user_id}.json", timeout=10)
        if r.ok and isinstance(r.json(), dict):
            return r.json()
    except Exception as e:
        print("DB read error:", e)
    return {}


def save_user_data(user_id, payload):
    try:
        requests.patch(f"{DB_URL}/users/{user_id}.json", json=payload, timeout=10)
    except Exception as e:
        print("DB write error:", e)


def ensure_user_registered(message):
    uid = message.from_user.id
    full_name = " ".join([p for p in [message.from_user.first_name, message.from_user.last_name] if p]) or message.from_user.username or str(uid)
    existing = get_user_data(uid)
    if "balance" not in existing:
        save_user_data(uid, {"name": full_name, "balance": 0})
        existing["balance"] = 0
    else:
        save_user_data(uid, {"name": full_name})
    return existing


def main_menu_keyboard(uid):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)

    if MINI_APP_URL.startswith("https://"):
        kb.row(types.KeyboardButton("🎮 Play Reche Bingo", web_app=types.WebAppInfo(url=MINI_APP_URL)))
    else:
        kb.row(types.KeyboardButton("🎮 Play Reche Bingo"))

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


@bot.message_handler(commands=["start"])
def handle_start(message):
    uid = message.from_user.id
    user_sessions.pop(uid, None)
    data = ensure_user_registered(message)
    bal = int(data.get("balance", 0))
    bot.send_message(
        message.chat.id,
        f"🎲 እንኳን ወደ <b>Reche Bingo</b> በደህና መጡ!\n"
        f"ቀሪ ሂሳብዎ፦ <b>{bal:,} ETB</b>\n\n"
        f"ለመጫወት <b>🎮 Play Reche Bingo</b> ይንኩ።",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(commands=["add"])
def handle_admin_add(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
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
    bot.reply_to(message, f"✅ ለ <code>{target_uid}</code> <b>+{amt:,} ETB</b> ተጨምሯል። አዲስ ሂሳብ፦ <b>{new_bal:,} ETB</b>")
    try:
        bot.send_message(target_uid, f"✅ የገቢ ክፍያዎ ተረጋግጧል! <b>+{amt:,} ETB</b> ወደ ሂሳብዎ ገብቷል። አዲስ ሂሳብ፦ <b>{new_bal:,} ETB</b>")
    except Exception:
        pass


@bot.message_handler(func=lambda m: m.text == "< Menu")
def handle_back_menu(message):
    send_main_menu(message.chat.id, message.from_user.id)


@bot.message_handler(func=lambda m: m.text == "💳 Check Balance")
def handle_balance(message):
    uid = message.from_user.id
    data = ensure_user_registered(message)
    bal = int(data.get("balance", 0))
    bot.send_message(
        message.chat.id,
        f"💳 <b>Check Balance</b>\nቀሪ ሂሳብ፦ <b>{bal:,} ETB</b>\nID፦ <code>{uid}</code>",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(func=lambda m: m.text == "📣 Invite")
def handle_invite(message):
    uid = message.from_user.id
    invite_link = f"https://t.me/{BOT_USERNAME}?start={uid}"
    bot.send_message(
        message.chat.id,
        f"📣 <b>Invite Friends</b>\nጓደኞችዎን በዚህ ሊንክ ይጋብዙ፦\n<code>{invite_link}</code>",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(func=lambda m: m.text == "📘 How To Play")
def handle_how_to_play(message):
    uid = message.from_user.id
    bot.send_message(
        message.chat.id,
        "📘 <b>How To Play Reche Bingo</b>\n"
        "• 1 ካርቴላ = <b>10 ETB</b> (በአንድ ዙር እስከ <b>2 ካርቴላ</b> መምረጥ ይቻላል)\n"
        "• ካርቴላ ለመምረጥ <b>20 ሰከንድ</b> ይሰጣል፣ ከዚያ ሲስተሙ በራሱ ቁጥር ይጠራል\n"
        "• አግድም፣ ቋሚ ወይም ሰያፍ መስመር ሲሟላ <b>BINGO!</b> ይጫኑ — የሽልማቱ <b>50%</b> ለአሸናፊ ይሆናል",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(func=lambda m: m.text == "☎️ Contact Us")
def handle_contact_us(message):
    uid = message.from_user.id
    bot.send_message(
        message.chat.id,
        f"☎️ <b>Contact Us</b>\n"
        f"• Telebirr፦ <code>{TELEBIRR_ACC}</code>\n"
        f"• CBE፦ <code>{CBE_ACC}</code>\n"
        f"• Admin ID፦ <code>{ADMIN_ID}</code>",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(func=lambda m: m.text == "👥 Join Us")
def handle_join_us(message):
    uid = message.from_user.id
    bot.send_message(
        message.chat.id,
        f"👥 <b>Join Us</b>\nየጨዋታ ማስታወቂያዎችን ለማግኘት ይቀላቀሉ፦\n{CHANNEL_URL}",
        reply_markup=main_menu_keyboard(uid),
    )


@bot.message_handler(func=lambda m: m.text == "🎁 Transfer")
def handle_transfer_start(message):
    uid = message.from_user.id
    data = ensure_user_registered(message)
    bal = int(data.get("balance", 0))
    user_sessions[uid] = {"step": "transfer_target"}
    bot.send_message(
        message.chat.id,
        f"🎁 <b>Transfer Balance</b>\nቀሪ ሂሳብዎ፦ <b>{bal:,} ETB</b>\n\n"
        f"ብር የሚልኩለትን ተጫዋች <b>Telegram ID</b> ይላኩ፦",
        reply_markup=back_menu_keyboard(),
    )


@bot.message_handler(func=lambda m: m.text == "🛡️ Admin Help" and m.from_user.id == ADMIN_ID)
def handle_admin_help(message):
    bot.send_message(
        message.chat.id,
        "🛡️ <b>የአድሚን ትዕዛዞች</b>\n"
        "• Balance ለመጨመር፦ <code>/add USER_ID AMOUNT</code>\n"
        "• ለምሳሌ፦ <code>/add 7253155766 200</code>",
        reply_markup=main_menu_keyboard(message.from_user.id),
    )


@bot.message_handler(func=lambda m: m.text == "💰 Deposit")
def handle_deposit_menu(message):
    uid = message.from_user.id
    ensure_user_registered(message)
    user_sessions[uid] = {"step": "deposit_amount"}
    bot.send_message(
        message.chat.id,
        "💰 <b>Deposit</b>\n\n"
        "Choose an amount, or type one (50–500,000 ETB).",
        reply_markup=amount_selector_keyboard(),
    )


@bot.message_handler(func=lambda m: m.text == "🏧 Withdraw")
def handle_withdraw_menu(message):
    uid = message.from_user.id
    data = ensure_user_registered(message)
    bal = int(data.get("balance", 0))
    user_sessions[uid] = {"step": "withdraw_amount"}
    bot.send_message(
        message.chat.id,
        f"🏧 <b>Withdraw</b>\n"
        f"ቀሪ ሂሳብ፦ <b>{bal:,} ETB</b>\n\n"
        f"Choose an amount, or type one (50–500,000 ETB).",
        reply_markup=amount_selector_keyboard(),
    )


@bot.message_handler(func=lambda m: True)
def handle_session_or_fallback(message):
    uid = message.from_user.id
    text = (message.text or "").strip()
    session = user_sessions.get(uid)

    if not session:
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
            bot.send_message(message.chat.id, f"❌ ቀሪ ሂሳብዎ (<b>{sender_bal:,} ETB</b>) በቂ አይደለም።", reply_markup=back_menu_keyboard())
            return
        target_uid = session.get("target_uid")
        target_data = get_user_data(target_uid)
        target_bal = int(target_data.get("balance", 0))

        new_sender_bal = max(0, sender_bal - amt)
        new_target_bal = target_bal + amt
        save_user_data(uid, {"balance": new_sender_bal})
        save_user_data(target_uid, {"balance": new_target_bal})

        try:
            bot.send_message(target_uid, f"🎁 ከ <code>{uid}</code> <b>+{amt:,} ETB</b> ተልኮልዎታል። አዲስ ሂሳብ፦ <b>{new_target_bal:,} ETB</b>")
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
        session["step"] = "deposit_tx"
        bot.send_message(
            message.chat.id,
            f"💰 የተመረጠ የገቢ መጠን፦ <b>{amt:,} ETB</b>\n\n"
            f"እባክዎ <b>{amt:,} ETB</b> ወደሚከተሉት አካውንቶች ያስገቡ፦\n"
            f"• Telebirr፦ <code>{TELEBIRR_ACC}</code>\n"
            f"• CBE፦ <code>{CBE_ACC}</code>\n\n"
            f"ከዚያ <b>Transaction ID</b> ይላኩ፦",
            reply_markup=back_menu_keyboard(),
        )
        return

    if step == "deposit_tx":
        if not text:
            bot.send_message(message.chat.id, "እባክዎ ትክክለኛ Transaction ID ይላኩ።", reply_markup=back_menu_keyboard())
            return
        amt = session.get("amount", 0)
        full_name = " ".join([p for p in [message.from_user.first_name, message.from_user.last_name] if p]) or message.from_user.username or str(uid)
        record = {
            "userId": uid,
            "name": full_name,
            "amount": amt,
            "tx": text,
            "time": int(time.time() * 1000),
            "status": "pending",
        }
        try:
            requests.post(f"{DB_URL}/deposits/{uid}.json", json=record, timeout=10)
        except Exception as e:
            print("Deposit post error:", e)

        try:
            bot.send_message(
                ADMIN_ID,
                f"📥 <b>አዲስ የገቢ ጥያቄ (Deposit)</b>\n"
                f"• ተጫዋች፦ {full_name} (<code>{uid}</code>)\n"
                f"• መጠን፦ <b>{amt:,} ETB</b>\n"
                f"• Transaction ID፦ <code>{text}</code>\n\n"
                f"ለማጽደቅ፦ <code>/add {uid} {amt}</code>",
            )
        except Exception as e:
            print("Admin notify error:", e)

        send_main_menu(
            message.chat.id,
            uid,
            f"✅ የ <b>{amt:,} ETB</b> ገቢ ጥያቄዎ (TX: <code>{text}</code>) ተልኳል። አድሚኑ ሲያረጋግጥ ወደ ሂሳብዎ ይገባል።",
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
        session["step"] = "withdraw_account"
        bot.send_message(
            message.chat.id,
            f"🏧 የተመረጠ የወጪ መጠን፦ <b>{amt:,} ETB</b>\n\n"
            f"እባክዎ የሚቀበሉበትን <b>Telebirr ስልክ</b> ወይም <b>CBE አካውንት</b> ይላኩ፦",
            reply_markup=back_menu_keyboard(),
        )
        return

    if step == "withdraw_account":
        if not text:
            bot.send_message(message.chat.id, "እባክዎ ስልክ ወይም CBE አካውንት ይላኩ።", reply_markup=back_menu_keyboard())
            return
        amt = session.get("amount", 0)
        data = get_user_data(uid)
        old_bal = int(data.get("balance", 0))
        if amt > old_bal:
            send_main_menu(message.chat.id, uid, f"❌ ቀሪ ሂሳብዎ (<b>{old_bal:,} ETB</b>) በቂ አይደለም።")
            return
        new_bal = max(0, old_bal - amt)
        save_user_data(uid, {"balance": new_bal})

        full_name = " ".join([p for p in [message.from_user.first_name, message.from_user.last_name] if p]) or message.from_user.username or str(uid)
        record = {
            "userId": uid,
            "name": full_name,
            "amount": amt,
            "account": text,
            "remainingBalance": new_bal,
            "time": int(time.time() * 1000),
            "status": "pending",
        }
        try:
            requests.post(f"{DB_URL}/withdrawals/{uid}.json", json=record, timeout=10)
        except Exception as e:
            print("Withdraw post error:", e)

        try:
            bot.send_message(
                ADMIN_ID,
                f"📤 <b>አዲስ የወጪ ጥያቄ (Withdraw)</b>\n"
                f"• ተጫዋች፦ {full_name} (<code>{uid}</code>)\n"
                f"• መጠን፦ <b>{amt:,} ETB</b>\n"
                f"• መቀበያ አካውንት፦ <code>{text}</code>\n"
                f"• ቀሪ ሂሳብ፦ <b>{new_bal:,} ETB</b>",
            )
        except Exception as e:
            print("Admin notify error:", e)

        send_main_menu(
            message.chat.id,
            uid,
            f"✅ የ <b>{amt:,} ETB</b> ወጪ ጥያቄዎ ተመዝግቧል።\n"
            f"መቀበያ፦ <code>{text}</code>\n"
            f"አዲስ ቀሪ ሂሳብ፦ <b>{new_bal:,} ETB</b>",
        )


if __name__ == "__main__":
    print("Reche Bingo bot started...")
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
