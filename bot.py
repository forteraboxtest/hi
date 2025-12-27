import asyncio, re, json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)
from telegram.request import HTTPXRequest

# ---------- CONFIG ----------
BOT_TOKEN = "8236918919:AAF4weazK7-HuYQI6ewCk39t753fBC9GhA0"
ADMIN_ID = 5482596281  # Your Telegram ID
users = {}
USERS_FILE = "users.json"

# ---------- STATES ----------
WELCOME, LIB, ARCH, HEX_CHART, HEX_SELECT, CUSTOM_HEX, GET_OFFSETS, FINAL_CHOICE = range(8)

# ---------- HEX PRESETS ----------
HEX_64 = {
    "RET0": "00 00 80 D2 C0 03 5F D6",
    "RET":  "C0 03 5F D6",
    "NOP":  "1F 20 03 D5",
    "RET1": "01 00 80 D2 C0 03 5F D6"
}
HEX_32 = {
    "RET": "00 20 70 47",
    "RET0": "05 00 A0 E3 1E FF 2F E1"
}

# ---------- LIBRARIES ----------
LIBS = [
    ("🧩 libUE4.so", "libUE4.so"),
    ("⚙️ libanogs.so", "libanogs.so"),
    ("🎯 libTBlueData.so", "libTBlueData.so"),
    ("🧊 libhdmpve.so", "libhdmpve.so"),
    ("🔊 libAntsVoice.so", "libAntsVoice.so")
]

# ---------- USER TRACKING ----------
def save_users():
    try:
        with open(USERS_FILE, "w") as f:
            json.dump(users, f, indent=4)
    except Exception as e:
        print(f"Error saving users: {e}")

def load_users():
    global users
    try:
        with open(USERS_FILE, "r") as f:
            users = json.load(f)
    except FileNotFoundError:
        users = {}
    except Exception as e:
        print(f"Error loading users: {e}")
        users = {}

def add_task(user_id, username):
    uid = str(user_id)
    if uid not in users:
        users[uid] = {"username": username or "Unknown", "tasks": 0}
    users[uid]["tasks"] += 1
    save_users()

# ---------- HELPERS ----------
def make_lib_keyboard():
    kb = []
    row = []
    for i, (label, cb) in enumerate(LIBS, 1):
        row.append(InlineKeyboardButton(label, callback_data=f"lib|{cb}"))
        if i % 2 == 0:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    return InlineKeyboardMarkup(kb)

def make_hex_keyboard(arch):
    if arch == "64bit":
        kb = [
            [InlineKeyboardButton("RET0", callback_data="hex64|RET0"),
             InlineKeyboardButton("RET", callback_data="hex64|RET")],
            [InlineKeyboardButton("NOP", callback_data="hex64|NOP"),
             InlineKeyboardButton("RET1", callback_data="hex64|RET1")],
            [InlineKeyboardButton("✍️ Custom HEX", callback_data="hex|custom")]
        ]
    else:
        kb = [
            [InlineKeyboardButton("RET", callback_data="hex32|RET"),
             InlineKeyboardButton("RET0", callback_data="hex32|RET0")],
            [InlineKeyboardButton("✍️ Custom HEX", callback_data="hex|custom")]
        ]
    return InlineKeyboardMarkup(kb)

def extract_offsets(text):
    # Find all sub_XXXXXXXX (case insensitive)
    subs = re.findall(r"sub_[0-9A-Fa-f]+", text, re.IGNORECASE)
    # Convert to 0xXXXXXXXX (uppercase hex)
    return [f"0x{s[4:].upper()}" for s in subs]

def make_final_keyboard():
    kb = [
        [InlineKeyboardButton("🧱 PATCH_LIB (Standard)", callback_data="final|patchlib")],
        [InlineKeyboardButton("⚙️ MemoryPatch (Advanced)", callback_data="final|memorypatch")]
    ]
    return InlineKeyboardMarkup(kb)

# ---------- HANDLERS ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = (
        "<b>🚀 WELCOME TO PATCHBOT</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "<b>All Libraries Supported</b>\n"
        "👨‍💻 Made by: NARUTO\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "Click Continue to start"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("⚡ CONTINUE ⚡", callback_data="welcome_continue")]])
    await update.message.reply_text(welcome, parse_mode="HTML", reply_markup=kb)
    return WELCOME

async def welcome_continue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    try:
        await query.message.delete()
    except:
        pass
    await query.message.reply_text("Select the library to start:", reply_markup=make_lib_keyboard())
    return LIB

async def lib_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    _, lib = query.data.split("|", 1)
    context.user_data["lib"] = lib
    try:
        await query.message.delete()
    except:
        pass
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("64 BIT", callback_data="arch|64bit"),
         InlineKeyboardButton("32 BIT", callback_data="arch|32bit")]
    ])
    await query.message.reply_text("Select your architecture type:", reply_markup=kb)
    return ARCH

async def arch_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    arch = query.data.split("|", 1)[1]
    context.user_data["arch"] = arch
    try:
        await query.message.delete()
    except:
        pass
    if arch == "64bit":
        chart_text = (
            "<b>64 BIT HEX CHART</b>\n\n"
            "RET   →  C0 03 5F D6\n"
            "RET0  →  00 00 80 D2 C0 03 5F D6\n"
            "NOP   →  1F 20 03 D5\n"
            "RET1  →  01 00 80 D2 C0 03 5F D6"
        )
    else:
        chart_text = (
            "<b>32 BIT HEX CHART</b>\n\n"
            "RET   →  00 20 70 47\n"
            "RET0  →  05 00 A0 E3 1E FF 2F E1"
        )
    kb_chart = InlineKeyboardMarkup([[InlineKeyboardButton("⚡ CONTINUE ⚡", callback_data="arch_continue")]])
    await query.message.reply_text(chart_text, parse_mode="HTML", reply_markup=kb_chart)
    return HEX_CHART

async def arch_continue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    try:
        await query.message.delete()
    except:
        pass
    arch = context.user_data.get("arch", "64bit")
    await query.message.reply_text("Select HEX preset or custom:", reply_markup=make_hex_keyboard(arch))
    return HEX_SELECT

async def hex_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    payload = query.data

    if payload == "hex|custom":
        try:
            await query.message.delete()
        except:
            pass
        await query.message.reply_text(
            "✍️ Send your custom HEX bytes now (e.g. `90 00 00 58 C0 03 5F D6`):",
            parse_mode="Markdown"
        )
        return CUSTOM_HEX

    kind, code = payload.split("|", 1)
    if kind == "hex64":
        hex_val = HEX_64.get(code)
    elif kind == "hex32":
        hex_val = HEX_32.get(code)
    else:
        hex_val = None

    if not hex_val:
        await query.message.reply_text("⚠️ Unknown hex preset.")
        return HEX_SELECT

    context.user_data["hex"] = hex_val
    try:
        await query.message.delete()
    except:
        pass

    await update.effective_chat.send_message(
        "📥 Send your function names (must start with <code>sub_</code>):\n\n"
        "<b>Example:</b>\n"
        "<code>sub_30472 sub_51F990 sub_1492728</code>",
        parse_mode="HTML"
    )
    return GET_OFFSETS

async def custom_hex_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not re.search(r"[0-9A-Fa-f]", text, re.IGNORECASE):
        await update.message.reply_text(
            "⚠️ Invalid HEX format!\nExample: <code>90 00 00 58 C0 03 5F D6</code>",
            parse_mode="HTML"
        )
        return CUSTOM_HEX

    parts = [p.upper() for p in re.split(r'[\s,]+', text) if p.strip()]
    context.user_data["hex"] = " ".join(parts)

    await update.message.reply_text(
        f"✅ Custom HEX set: <code>{context.user_data['hex']}</code>\n\n"
        "📥 Now send function names (must start with <code>sub_</code>):\n\n"
        "<b>Example:</b>\n"
        "<code>sub_30472 sub_51F990 sub_1492728</code>",
        parse_mode="HTML"
    )
    return GET_OFFSETS

async def offsets_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    offsets = extract_offsets(text)

    if not offsets:
        await update.message.reply_text(
            "⚠️ No valid function names found!\n\n"
            "❌ All names <b>must start with <code>sub_</code></b>\n\n"
            "<b>Correct examples:</b>\n"
            "<code>sub_30472</code>\n"
            "<code>sub_51F990 sub_1492728</code>\n"
            "<code>SUB_ABC123 sub_def456</code>",
            parse_mode="HTML"
        )
        return GET_OFFSETS

    context.user_data["offsets"] = offsets
    add_task(update.effective_user.id, update.effective_user.username)

    try:
        await update.message.delete()
    except:
        pass

    await update.message.reply_text("Choose output format:", reply_markup=make_final_keyboard())
    return FINAL_CHOICE

async def final_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    fmt = query.data.split("|", 1)[1]
    lib = context.user_data.get("lib", "libanogs.so")
    hex_code = context.user_data.get("hex", "C0 03 5F D6")
    offsets = context.user_data.get("offsets", [])

    if fmt == "patchlib":
        lines = [f'PATCH_LIB("{lib}","{off}","{hex_code}");' for off in offsets]
    else:
        lines = [f'MemoryPatch::createWithHex("{lib}",{off},"{hex_code}").Modify();' for off in offsets]

    out = "```cpp\n" + "\n".join(lines) + "\n```"
    await query.message.reply_text(out, parse_mode="Markdown")
    await query.message.reply_text("✅ Done! /start to generate another template.")
    context.user_data.clear()
    return ConversationHandler.END

# ---------- ADMIN ----------
async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⚠️ You are not admin.")
        return

    if not users:
        await update.message.reply_text("No users recorded yet.")
        return

    msg = f"📊 <b>Total Users:</b> {len(users)}\n\n"
    for i, (uid, data) in enumerate(users.items(), 1):
        username = data.get("username", "Unknown")
        tasks = data.get("tasks", 0)
        msg += f"{i}. @{username} — Tasks: <b>{tasks}</b>\n"

    await update.message.reply_text(msg, parse_mode="HTML")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Operation cancelled. /start to begin again.")
    context.user_data.clear()
    return ConversationHandler.END

# ---------- RUN ----------
def main():
    load_users()
    request = HTTPXRequest(connect_timeout=30, read_timeout=30)
    app = ApplicationBuilder().token(BOT_TOKEN).request(request).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            WELCOME: [CallbackQueryHandler(welcome_continue, pattern="^welcome_continue$")],
            LIB: [CallbackQueryHandler(lib_selected, pattern="^lib\\|")],
            ARCH: [CallbackQueryHandler(arch_selected, pattern="^arch\\|")],
            HEX_CHART: [CallbackQueryHandler(arch_continue, pattern="^arch_continue$")],
            HEX_SELECT: [CallbackQueryHandler(hex_selected, pattern="^(hex64|hex32|hex)\\|")],
            CUSTOM_HEX: [MessageHandler(filters.TEXT & ~filters.COMMAND, custom_hex_received)],
            GET_OFFSETS: [MessageHandler(filters.TEXT & ~filters.COMMAND, offsets_received)],
            FINAL_CHOICE: [CallbackQueryHandler(final_choice, pattern="^final\\|")]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_user=True,
        per_chat=False
    )

    app.add_handler(conv)
    app.add_handler(CommandHandler("list", list_users))

    print("🚀 PATCHBOT v6 Running - sub_XXXXXX Only Mode | User Tracking Enabled")
    app.run_polling()

if __name__ == "__main__":
    main()