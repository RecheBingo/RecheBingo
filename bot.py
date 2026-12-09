import threading
import time
import requests

BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"  # የBotFather token እዚህ ያስገቡ
FIREBASE_DB_URL = "https://reche-bingo-default-rtdb.firebaseio.com"
ADMIN_CHAT_IDS = []  # የእርስዎን numeric Telegram ID ያስገቡ፣ ለምሳሌ [7253155766]

API_BASE = f"https://api.telegram.org/bot{BOT_TOKEN}"


def _tg_post(method: str, payload: dict):
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("BOT_TOKEN is not set.")
        return None
    try:
        resp = requests.post(f"{API_BASE}/{method}", json=payload, timeout=10)
        if resp.ok:
            return resp.json()
        print(f"Telegram {method} failed:", resp.text)
    except Exception as e:
        print(f"Telegram {method} error:", e)
    return None


def send_player_message(user_id: str, text: str):
    if not user_id or str(user_id) == "guest_player":
        return
    _tg_post("sendMessage", {"chat_id": user_id, "text": text})


def send_admin_request_with_buttons(req_type: str, uid: str, entry_id: str, item: dict):
    # callback_data length must stay <= 64 bytes
    short_type = "dep" if req_type == "deposit" else "wd"
    approve_cb = f"act|app|{short_type}|{uid}|{entry_id}"
    reject_cb = f"act|rej|{short_type}|{uid}|{entry_id}"

    if req_type == "deposit":
        text = (
            "💳 <b>አዲስ የገቢ ጥያቄ (Deposit)</b>\n"
            f"👤 ተጫዋች: <code>{item.get('name', uid)}</code> (<code>{item.get('userId', uid)}</code>)\n"
            f"🏦 ዘዴ: <b>{item.get('method', '-')}</b>\n"
            f"💰 መጠን: <b>{item.get('amount', 0)} ETB</b>\n"
            f"🧾 TX ID: <code>{item.get('tx', '-')}</code>"
        )
    else:
        text = (
            "💸 <b>አዲስ የወጪ ጥያቄ (Withdraw)</b>\n"
            f"👤 ተጫዋች: <code>{item.get('name', uid)}</code> (<code>{item.get('userId', uid)}</code>)\n"
            f"🏦 ዘዴ: <b>{item.get('method', '-')}</b>\n"
            f"💰 መጠን: <b>{item.get('amount', 0)} ETB</b>\n"
            f"📱 አካውንት: <code>{item.get('account', '-')}</code>\n"
            f"💼 ቀሪ ሂሳብ: <b>{item.get('remainingBalance', 0)} ETB</b>"
        )

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "✅ አጽድቅ (Approve)", "callback_data": approve_cb[:64]},
                {"text": "❌ አትቀበል (Reject)", "callback_data": reject_cb[:64]},
            ]
        ]
    }

    for admin_id in ADMIN_CHAT_IDS:
        _tg_post(
            "sendMessage",
            {
                "chat_id": admin_id,
                "text": text,
                "parse_mode": "HTML",
                "reply_markup": reply_markup,
            },
        )


def _get_user_balance(uid: str) -> int:
    res = requests.get(f"{FIREBASE_DB_URL}/users/{uid}.json", timeout=10)
    if res.ok and isinstance(res.json(), dict):
        bal = res.json().get("balance", 0)
        return int(bal) if isinstance(bal, (int, float)) else 0
    return 0


def _set_user_balance(uid: str, new_bal: int):
    requests.patch(
        f"{FIREBASE_DB_URL}/users/{uid}.json",
        json={"balance": max(0, int(new_bal))},
        timeout=10,
    )


def handle_wallet_callback(callback_query: dict):
    cb_id = callback_query.get("id")
    from_user = callback_query.get("from", {})
    clicker_id = from_user.get("id")
    data = callback_query.get("data", "")
    msg = callback_query.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")

    if not data.startswith("act|"):
        return

    if ADMIN_CHAT_IDS and clicker_id not in ADMIN_CHAT_IDS and str(clicker_id) not in [str(x) for x in ADMIN_CHAT_IDS]:
        _tg_post("answerCallbackQuery", {"callback_query_id": cb_id, "text": "❌ Admin ፍቃድ የለዎትም።", "show_alert": True})
        return

    parts = data.split("|")
    if len(parts) != 5:
        return

    _, decision, short_type, uid, entry_id = parts
    node = "deposits" if short_type == "dep" else "withdrawals"
    item_url = f"{FIREBASE_DB_URL}/{node}/{uid}/{entry_id}.json"

    res = requests.get(item_url, timeout=10)
    item = res.json() if res.ok else None
    if not isinstance(item, dict):
        _tg_post("answerCallbackQuery", {"callback_query_id": cb_id, "text": "⚠️ ጥያቄው አልተገኘም።", "show_alert": True})
        return

    if item.get("status") != "pending":
        _tg_post(
            "answerCallbackQuery",
            {"callback_query_id": cb_id, "text": f"ℹ️ ቀድሞ {item.get('status')} ተደርጓል።", "show_alert": True},
        )
        return

    amount = int(item.get("amount", 0))
    target_uid = str(item.get("userId", uid))

    if short_type == "dep":
        if decision == "app":
            new_bal = _get_user_balance(target_uid) + amount
            _set_user_balance(target_uid, new_bal)
            requests.patch(item_url, json={"status": "approved", "notified": True}, timeout=10)
            send_player_message(target_uid, f"✅ የ {amount} ETB ገቢዎ ጸድቋል! አዲስ ሂሳብዎ: {new_bal} ETB")
            status_badge = "✅ <b>ጸድቋል (APPROVED)</b>"
            toast = "ገቢው ጸድቆ balance ተጨምሯል።"
        else:
            requests.patch(item_url, json={"status": "rejected", "notified": True}, timeout=10)
            send_player_message(target_uid, f"❌ የ {amount} ETB ገቢ ጥያቄዎ አልተቀበለም።")
            status_badge = "❌ <b>ተቀባይነት አላገኘም (REJECTED)</b>"
            toast = "ገቢው ተከልክሏል።"
    else:
        if decision == "app":
            requests.patch(item_url, json={"status": "approved", "notified": True}, timeout=10)
            send_player_message(target_uid, f"✅ የ {amount} ETB ወጪ ጥያቄዎ ጸድቆ ተልኳል።")
            status_badge = "✅ <b>ጸድቋል (APPROVED)</b>"
            toast = "ወጪው ጸድቋል።"
        else:
            refunded_bal = _get_user_balance(target_uid) + amount
            _set_user_balance(target_uid, refunded_bal)
            requests.patch(item_url, json={"status": "rejected", "notified": True}, timeout=10)
            send_player_message(target_uid, f"❌ የ {amount} ETB ወጪ ጥያቄዎ አልተቀበለም፤ ብሩ ወደ ሂሳብዎ ተመልሷል ({refunded_bal} ETB)።")
            status_badge = "❌ <b>ተቀባይነት አላገኘም (REJECTED - Refunded)</b>"
            toast = "ወጪው ተከልክሎ ብሩ ተመልሷል።"

    _tg_post("answerCallbackQuery", {"callback_query_id": cb_id, "text": toast, "show_alert": False})

    if chat_id and message_id:
        old_text = msg.get("text", "")
        updated_text = f"{old_text}\n\nሁኔታ: {status_badge}"
        _tg_post(
            "editMessageText",
            {
                "chat_id": chat_id,
                "message_id": message_id,
                "text": updated_text,
                "parse_mode": "HTML",
            },
        )


def _watch_and_poll_loop():
    last_update_id = 0
    while True:
        try:
            # 1. Poll Telegram button callbacks
            upd_res = requests.get(
                f"{API_BASE}/getUpdates",
                params={"offset": last_update_id + 1, "timeout": 3, "allowed_updates": '["callback_query"]'},
                timeout=12,
            )
            if upd_res.ok and upd_res.json().get("ok"):
                for upd in upd_res.json().get("result", []):
                    last_update_id = max(last_update_id, int(upd.get("update_id", 0)))
                    if "callback_query" in upd:
                        handle_wallet_callback(upd["callback_query"])

            # 2. Check new unnotified deposits
            dep_res = requests.get(f"{FIREBASE_DB_URL}/deposits.json", timeout=10)
            if dep_res.ok and isinstance(dep_res.json(), dict):
                for uid, entries in dep_res.json().items():
                    if not isinstance(entries, dict):
                        continue
                    for entry_id, item in entries.items():
                        if isinstance(item, dict) and item.get("notified") is False:
                            send_admin_request_with_buttons("deposit", uid, entry_id, item)
                            requests.patch(
                                f"{FIREBASE_DB_URL}/deposits/{uid}/{entry_id}.json",
                                json={"notified": True},
                                timeout=10,
                            )

            # 3. Check new unnotified withdrawals
            wd_res = requests.get(f"{FIREBASE_DB_URL}/withdrawals.json", timeout=10)
            if wd_res.ok and isinstance(wd_res.json(), dict):
                for uid, entries in wd_res.json().items():
                    if not isinstance(entries, dict):
                        continue
                    for entry_id, item in entries.items():
                        if isinstance(item, dict) and item.get("notified") is False:
                            send_admin_request_with_buttons("withdraw", uid, entry_id, item)
                            requests.patch(
                                f"{FIREBASE_DB_URL}/withdrawals/{uid}/{entry_id}.json",
                                json={"notified": True},
                                timeout=10,
                            )
        except Exception as e:
            print("Wallet & callback loop error:", e)

        time.sleep(3)


threading.Thread(target=_watch_and_poll_loop, daemon=True).start()
