import time
import requests
import telebot
from telebot.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    WebAppInfo,
)

# ====== የReche Bingo መቼቶች ======
BOT_TOKEN = "9024782426:AAH_-2atxvUXsaxjFd7D1SVPZQZThzy3LUI".strip().replace(" ", "")
WEBAPP_URL = "https://rechebingo.github.io/RecheBingo/".strip()
DB_URL = "https://reche-bingo-default-rtdb.firebaseio.com"

TELEBIRR_PHONE = "0931449126"
TELEBIRR_NAME = "Demeke Neguse"
CBE_ACCOUNT = "1000244697791"
CBE_NAME = "Demeke Neguse"
GROUP_LINK = "https://t.me/RecheBingoBot"
ADMIN_USERNAME = "@RecheBingoBot"
# ==================================

bot = telebot.TeleBot(BOT_TOKEN)


def get_user_balance(tg_id: int, full_name: str) -> int:
    bal = 0
    try:
        r = requests.get(f"{DB_URL}/users/{tg_id}.json", timeout=8)
        data = r.json()
        if isinstance(data, dict) and isinstance(data.get("balance"), (int, float)):
            bal = int(round(data["balance"]))
        else:
            requests.patch(
                f"{DB_URL}/users/{tg_id}.json",
                json={"name": full_name, "balance": 0},
                timeout=8,
            )
    except Exception as e:
        print("DB balance check error:", e)
    return max(0, bal)


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn_play = KeyboardButton("🎲 Play Reche Bingo", web_app=WebAppInfo(url=WEBAPP_URL))
    btn_deposit = KeyboardButton("💳 Deposit 💰")
    btn_withdraw = KeyboardButton("💸 Withdraw 💰")
    btn_balance = KeyboardButton("💰 Balance")
    btn_rules = KeyboardButton("📜 How to Play")
    btn_group = KeyboardButton("👥 Join Group")
    btn_contact = KeyboardButton("📞 Contact Us")

    kb.add(btn_play)
    kb.add(btn_deposit, btn_withdraw)
    kb.add(btn_balance, btn_rules)
    kb.add(btn_group, btn_contact)
    return kb


@bot.message_handler(commands=["start"])
def handle_start(message):
    print("GOT START:", message.chat.id)
    u = message.from_user
    full_name = " ".join([x for x in [u.first_name, u.last_name] if x]) or (u.username or "ተጫዋች")
    bal = get_user_balance(u.id, full_name)

    text = (
        f"🎲 *Welcome to Reche Bingo, {full_name}!*\n"
        f"💰 *Balance:* `{bal} ብር`\n\n"
        "ካርቴላ ይምረጡ፣ የሚጠሩትን ቁጥሮች ይከታተሉ እና *BINGO* በማለት ያሸንፉ!\n"
        "ለመጫወት ከታች ያለውን *🎲 Play Reche Bingo* ይጫኑ።"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


@bot.message_handler(func=lambda m: m.text == "💰 Balance")
def handle_balance(message):
    u = message.from_user
    full_name = " ".join([x for x in [u.first_name, u.last_name] if x]) or (u.username or "ተጫዋች")
    bal = get_user_balance(u.id, full_name)
    bot.send_message(
        message.chat.id,
        f"💰 *የእርስዎ ቀሪ ሂሳብ (Balance):* `{bal} ብር`\n"
        f"🆔 *ID:* `{u.id}`",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


@bot.message_handler(func=lambda m: m.text == "💳 Deposit 💰")
def handle_deposit(message):
    text = (
        "💳 *ገቢ ማድረጊያ (Deposit)*\n\n"
        f"📱 *Telebirr:* `{TELEBIRR_PHONE}` ({TELEBIRR_NAME})\n"
        f"🏦 *CBE Birr:* `{CBE_ACCOUNT}` ({CBE_NAME})\n\n"
        "1️⃣ ከላይ ባለው አካውንት ብር ይላኩ\n"
        "2️⃣ *🎲 Play Reche Bingo* ገብተው *+ ገቢ (Deposit)* በመንካት የደረሰኝ ኮድ/SMS ያስገቡ\n"
        "3️⃣ አድሚኑ ሲያጸድቅ ሂሳብዎ ወዲያውኑ ይጨምራል"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


@bot.message_handler(func=lambda m: m.text == "💸 Withdraw 💰")
def handle_withdraw(message):
    text = (
        "💸 *ወጪ ማውጫ (Withdraw)*\n\n"
        "ወጪ ለማውጣት *🎲 Play Reche Bingo* ከፍተው *- ወጪ (Withdraw)* ይጫኑ፣ "
        "የመቀበያ ስልክ/CBE አካውንት እና የብር መጠን አስገብተው ያስገቡ።"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


@bot.message_handler(func=lambda m: m.text == "📜 How to Play")
def handle_how_to_play(message):
    text = (
        "📜 *የReche Bingo ጨዋታ ህግጋት*\n\n"
        "• 1 ካርቴላ = 10 ብር\n"
        "• በአንድ ዙር እስከ 3 ካርቴላ መምረጥ ይችላሉ\n"
        "• የተጠሩትን ቁጥሮች በ5×5 ሰሌዳዎ ላይ ምልክት ያድርጉ\n"
        "• አግድም፣ ቋሚ ወይም ሰያፍ መስመር ሲያሟሉ *🏆 BINGO!* ይጫኑ"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


@bot.message_handler(func=lambda m: m.text == "👥 Join Group")
def handle_group(message):
    bot.send_message(
        message.chat.id,
        f"👥 *የReche Bingo ግሩፕ:*\n{GROUP_LINK}",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


@bot.message_handler(func=lambda m: m.text == "📞 Contact Us")
def handle_contact(message):
    bot.send_message(
        message.chat.id,
        f"📞 *ድጋፍ እና አድሚን:*\n{ADMIN_USERNAME}\n"
        f"Telebirr: `{TELEBIRR_PHONE}` | CBE: `{CBE_ACCOUNT}`",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


if __name__ == "__main__":
    bot.remove_webhook()
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
        except Exception as e:
            print("Polling error, retrying in 3s:", e)
            time.sleep(3)
