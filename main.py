import telebot, razorpay, json, os, uuid, time, random
from telebot import types
from datetime import datetime, timedelta

# --- CONFIG ---
TOKEN = "8605579853:AAGQMIxX30j93GPpH7RnDLBrGvU_ieur7wA"
RZP_ID = "rzp_test_SR49M7WzYgNEca"
RZP_SEC = "nQK3qocixBFneDLbn5uHMb5y"
ADMIN_ID = 7004552573
DB_FILE = "army_final_db.json"

bot = telebot.TeleBot(TOKEN, threaded=True, num_threads=20)
rzp = razorpay.Client(auth=(RZP_ID, RZP_SEC))

# --- DB ENGINE ---
def load_db():
    if not os.path.exists(DB_FILE):
        return {"users": {}, "coupons": {"Basic 1": [], "Basic 2": [], "Basic 5": []}, "orders": {}}
    try:
        with open(DB_FILE, 'r') as f: return json.load(f)
    except: return {"users": {}, "coupons": {"Basic 1": [], "Basic 2": [], "Basic 5": []}, "orders": {}}

def save_db(data):
    with open(DB_FILE, 'w') as f: json.dump(data, f, indent=4)

# --- MENU ---
def main_menu():
    mk = types.InlineKeyboardMarkup(row_width=2)
    mk.add(types.InlineKeyboardButton("🛍️ SHOP", callback_data="shop"),
           types.InlineKeyboardButton("📊 STOCK", callback_data="stock"))
    mk.add(types.InlineKeyboardButton("👥 REFER", callback_data="refer"),
           types.InlineKeyboardButton("📜 HISTORY", callback_data="history"))
    mk.add(types.InlineKeyboardButton("💰 REDEEM", callback_data="redeem"),
           types.InlineKeyboardButton("🎡 SPIN", callback_data="spin_info"))
    mk.add(types.InlineKeyboardButton("👨‍💻 ADMIN", url="https://t.me/INPUT03"))
    return mk

@bot.message_handler(commands=['start'])
def start(m):
    uid = str(m.chat.id); db = load_db()
    if uid not in db['users']:
        db['users'][uid] = {"coins": 0, "history": [], "last_spin": "", "active_discount": None, "refs": 0}
        save_db(db)
    bot.send_message(uid, "🔱 **INPUT ARMY PRO SHOP**", reply_markup=main_menu(), parse_mode="Markdown")

# --- MASTER CALLBACK HANDLER ---
@bot.callback_query_handler(func=lambda c: True)
def master_callback(c):
    uid = str(c.message.chat.id); db = load_db(); mid = c.message.id
    bot.answer_callback_query(c.id)

    # --- 1. SPIN & SPIN NOW FIX ---
    if c.data == "spin_info":
        txt = "🎡 **DAILY SPIN**\n\nRewards: 5-20 Coins & 24h Discounts!"
        mk = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("🌀 SPIN NOW", callback_data="do_spin"))
        mk.add(types.InlineKeyboardButton("🔙 BACK", callback_data="home"))
        bot.edit_message_text(txt, uid, mid, reply_markup=mk, parse_mode="Markdown")

    elif c.data == "do_spin":
        today = datetime.now().strftime("%Y-%m-%d")
        if db['users'][uid].get('last_spin') == today:
            bot.send_message(uid, "❌ Aaj ka spin ho gaya!")
            return
        bot.edit_message_text("🎡 Spinning... [ ⏳ ]", uid, mid)
        time.sleep(1.5)
        rewards = [("5 Coins", "c5"), ("10 Coins", "c10"), ("3% OFF", "d3"), ("5% OFF", "d5"), ("Try Again", "x")]
        res_name, res_id = random.choice(rewards)
        db['users'][uid]['last_spin'] = today
        if res_id.startswith("c"): db['users'][uid]['coins'] += int(res_id[1:])
        elif res_id.startswith("d"):
            exp = (datetime.now() + timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
            db['users'][uid]['active_discount'] = {"val": int(res_id[1:]), "exp": exp}
        save_db(db)
        bot.edit_message_text(f"🎡 **RESULT:** {res_name}", uid, mid, reply_markup=main_menu(), parse_mode="Markdown")

    # --- 2. HISTORY BUTTON FIX ---
    elif c.data == "history":
        h = db['users'][uid].get('history', [])
        txt = "📜 **ORDER HISTORY:**\n\n" + ("\n".join([f"🆔 `{i['oid']}` | {i['status']} | ₹{i['amt']}" for i in h[-10:]]) if h else "No orders.")
        bot.edit_message_text(txt, uid, mid, reply_markup=main_menu(), parse_mode="Markdown")

    # --- 3. SHOP & STOCK FIX ---
    elif c.data == "shop":
        mk = types.InlineKeyboardMarkup(row_width=1)
        for n, p in [('Basic 1', 90), ('Basic 2', 170), ('Basic 5', 400)]:
            mk.add(types.InlineKeyboardButton(f"🛒 {n} - ₹{p}", callback_data=f"buy|{n}|{p}"))
        mk.add(types.InlineKeyboardButton("🔙 BACK", callback_data="home"))
        bot.edit_message_text("🛍️ **SELECT PLAN:**", uid, mid, reply_markup=mk, parse_mode="Markdown")

    elif c.data == "stock":
        s = db['coupons']; u = db['users'][uid]
        txt = f"🪙 **Coins: {u['coins']}**\n\n🛒 **Stock:**\n┕ Basic 1: `{len(s['Basic 1'])}` \n┕ Basic 2: `{len(s['Basic 2'])}` \n┕ Basic 5: `{len(s['Basic 5'])}`"
        bot.edit_message_text(txt, uid, mid, reply_markup=main_menu(), parse_mode="Markdown")

    # --- 4. BUY & VERIFY LOGIC ---
    elif c.data.startswith("buy|"):
        _, cat, price = c.data.split("|")
        if len(db['coupons'][cat]) == 0:
            bot.answer_callback_query(c.id, "❌ SOLD OUT!", show_alert=True); return
        # Discount check
        final_p = int(price); disc = db['users'][uid].get('active_discount')
        if disc and datetime.now() < datetime.strptime(disc['exp'], "%Y-%m-%d %H:%M:%S"):
            final_p -= (final_p * disc['val']) // 100
        oid = f"IA-{uuid.uuid4().hex[:5].upper()}"
        try:
            link = rzp.payment_link.create({"amount": final_p*100, "currency": "INR", "description": f"Order {oid}"})
            db['users'][uid]['history'].append({"oid": oid, "amt": final_p, "status": "⏳ PENDING", "date": datetime.now().strftime("%H:%M")})
            db['orders'][link['id']] = {"uid": uid, "oid": oid, "cat": cat}
            save_db(db)
            mk = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("💳 PAY NOW", url=link['short_url']))
            mk.add(types.InlineKeyboardButton("✅ VERIFY", callback_data=f"chk|{link['id']}"))
            bot.send_message(uid, f"🆔 Order: `{oid}`\n💰 Amt: ₹{final_p}", reply_markup=mk)
        except: bot.send_message(uid, "❌ Error")

    elif c.data.startswith("chk|"):
        pid = c.data.split("|")[1]; order = db['orders'].get(pid)
        if rzp.payment_link.fetch(pid)['status'] == 'paid':
            cat = order['cat']
            if db['coupons'][cat]:
                code = db['coupons'][cat].pop(0)
                for i in db['users'][uid]['history']: 
                    if i['oid'] == order['oid']: i['status'] = "✅ SUCCESS"
                save_db(db); bot.send_message(uid, f"✅ Code: `{code}`")
            else: bot.send_message(uid, "⚠️ Empty Stock")
        else: bot.answer_callback_query(c.id, "❌ Not Paid", show_alert=True)

    elif c.data == "home":
        bot.edit_message_text("🔱 **MAIN MENU**", uid, mid, reply_markup=main_menu(), parse_mode="Markdown")

if __name__ == "__main__":
    bot.remove_webhook()
    while True:
        try: bot.infinity_polling(timeout=20)
        except: time.sleep(5)

