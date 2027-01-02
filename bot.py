import os, sqlite3, tempfile
from html import escape
from datetime import date

from faster_whisper import WhisperModel
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, ContextTypes, filters

from parser import parse

model = WhisperModel("base.en", device="cpu", compute_type="int8")
db = sqlite3.connect("expenses.db")
db.execute("PRAGMA secure_delete = ON")  # overwrite deleted entries on disk
db.execute("""CREATE TABLE IF NOT EXISTS expenses
    (id INTEGER PRIMARY KEY, user INTEGER, day TEXT, amount REAL, item TEXT, category TEXT)""")
db.execute("CREATE TABLE IF NOT EXISTS users (user INTEGER PRIMARY KEY, name TEXT)")


ICONS = {"Food": "🍲", "Transport": "🚕", "Airtime & Data": "📱",
         "Bills": "💡", "Health": "💊", "Other": "🛒"}


def get_name(user_id):
    row = db.execute("SELECT name FROM users WHERE user=?", (user_id,)).fetchone()
    return row[0] if row else None


HELP = """How to log an expense, just type it:
spent 40 cedis on waakye
trotro fare 5 cedis
i spent 10 cedis on breakfast.
Commands:
/today - today's spending
/month - this month's spending
/undo - remove your last expense
/delete - erase all your expenses
/setname - change your name
/help - show this message"""


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP)


async def set_menu(app: Application):
    await app.bot.set_my_commands([
        BotCommand("today", "Today's spending"),
        BotCommand("month", "This month's spending"),
        BotCommand("undo", "Remove your last expense"),
        BotCommand("delete", "Erase all your expenses"),
        BotCommand("help", "How to use the bot"),
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = get_name(update.effective_user.id)
    if name:
        await update.message.reply_text(f"Welcome back, {name}! 👋")
    else:
        context.user_data["asking_name"] = True
        await update.message.reply_text("Hi! 👋 I'm your expense tracker. What's your name?")


async def save(update: Update, text: str, spoken=False):
    heard = f'🎙 I heard: "{escape(text)}"\n\n' if spoken else ""
    rows = parse(text)
    if not rows:
        await update.message.reply_html(
            heard + '🤔 I found no amount.\nTry "spent 40 cedis on waakye".')
        return
    with db:
        for amount, item, category in rows:
            db.execute("INSERT INTO expenses (user, day, amount, item, category) VALUES (?,?,?,?,?)",
                       (update.effective_user.id, date.today().isoformat(), amount, item, category))
    name = get_name(update.effective_user.id)
    saved = f"Saved, {escape(name)}!" if name else "Saved!"
    lines = [f"{ICONS[c]} {escape(i.capitalize())}: <b>GHS {a:,.2f}</b> ({escape(c)})"
             for a, i, c in rows]
    await update.message.reply_html(
        f"{heard}✅ <b>{saved}</b>\n" + "\n".join(lines) + "\n\nWrong? Send /undo")


async def voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.voice.get_file()
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "note.ogg")
        await file.download_to_drive(path)
        segments, _ = model.transcribe(path, language="en",
                                       initial_prompt="Spent 40 cedis on waakye. Trotro fare 5 cedis.")
        text = " ".join(s.text.strip() for s in segments)
    await save(update, text, spoken=True)


async def typed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    # A reply with no numbers, right after /start, is the person's name
    if context.user_data.get("asking_name") and not any(ch.isdigit() for ch in text):
        name = text[:40]
        with db:
            db.execute("INSERT OR REPLACE INTO users (user, name) VALUES (?,?)",
                       (update.effective_user.id, name))
        context.user_data["asking_name"] = False
        await update.message.reply_text(
            f"Nice to meet you, {name}! Send /help to see what I can do.")
        return
    await save(update, text)


async def report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    command = update.message.text.split()[0].lstrip("/").split("@")[0]
    since = date.today().isoformat() if command == "today" else date.today().replace(day=1).isoformat()
    rows = db.execute("""SELECT category, SUM(amount) FROM expenses WHERE user=? AND day>=?
                         GROUP BY category ORDER BY 2 DESC""",
                      (update.effective_user.id, since)).fetchall()
    title = "Today" if command == "today" else date.today().strftime("%B %Y")
    if not rows:
        await update.message.reply_html(f"📊 <b>{title}</b>\nNothing logged yet.")
        return
    body = "\n".join(f"{ICONS[c]} {escape(c)}: GHS {t:,.2f}" for c, t in rows)
    total = sum(t for _, t in rows)
    await update.message.reply_html(f"📊 <b>{title}</b>\n\n{body}\n\n<b>Total: GHS {total:,.2f}</b>")


async def undo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with db:
        row = db.execute("SELECT id, amount, item FROM expenses WHERE user=? ORDER BY id DESC LIMIT 1",
                         (update.effective_user.id,)).fetchone()
        if row:
            db.execute("DELETE FROM expenses WHERE id=?", (row[0],))
    await update.message.reply_text(f"🗑 Removed: {row[2]}, GHS {row[1]:,.2f}" if row else "Nothing to undo.")


async def delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["confirm_delete"] = True
    buttons = InlineKeyboardMarkup([[
        InlineKeyboardButton("Yes, delete all", callback_data="delete_yes"),
        InlineKeyboardButton("Cancel", callback_data="delete_no"),
    ]])
    await update.message.reply_text(
        "⚠️ Delete ALL your expenses? This cannot be undone.", reply_markup=buttons)


async def delete_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    # A button only works once, right after /delete
    pending = context.user_data.pop("confirm_delete", False)
    if query.data == "delete_no":
        text = "Cancelled. Nothing was deleted."
    elif not pending:
        text = "That button has expired. Send /delete again."
    else:
        with db:
            count = db.execute("DELETE FROM expenses WHERE user=?", (query.from_user.id,)).rowcount
        text = f"🗑 All your expenses are deleted ({count} removed)."
    await query.edit_message_text(text)


app = Application.builder().token(os.environ["BOT_TOKEN"]).post_init(set_menu).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("help", help_command))
app.add_handler(CommandHandler(["today", "month"], report))
app.add_handler(CommandHandler("undo", undo))
app.add_handler(CommandHandler("delete", delete))
app.add_handler(CallbackQueryHandler(delete_answer, pattern="^delete_"))
app.add_handler(MessageHandler(filters.VOICE, voice))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, typed))
app.run_polling()
