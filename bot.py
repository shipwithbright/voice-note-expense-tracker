import os, sqlite3, tempfile
from datetime import date

from faster_whisper import WhisperModel
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

from parser import parse

model = WhisperModel("base.en", device="cpu", compute_type="int8")
db = sqlite3.connect("expenses.db")
db.execute("""CREATE TABLE IF NOT EXISTS expenses
    (id INTEGER PRIMARY KEY, user INTEGER, day TEXT, amount REAL, item TEXT, category TEXT)""")


async def save(update: Update, text: str):
    rows = parse(text)
    if not rows:
        await update.message.reply_text(
            f'I heard: "{text}"\nNo amount found. Try "spent 40 cedis on waakye".')
        return
    with db:
        for amount, item, category in rows:
            db.execute("INSERT INTO expenses (user, day, amount, item, category) VALUES (?,?,?,?,?)",
                       (update.effective_user.id, date.today().isoformat(), amount, item, category))
    lines = [f"GHS {a:.2f} - {i} ({c})" for a, i, c in rows]
    await update.message.reply_text(
        f'I heard: "{text}"\nSaved:\n' + "\n".join(lines) + "\nWrong? Send /undo")


async def voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.voice.get_file()
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "note.ogg")
        await file.download_to_drive(path)
        segments, _ = model.transcribe(path, language="en",
                                       initial_prompt="Spent 40 cedis on waakye. Trotro fare 5 cedis.")
        text = " ".join(s.text.strip() for s in segments)
    await save(update, text)


async def typed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await save(update, update.message.text)


async def report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    command = update.message.text.split()[0].lstrip("/").split("@")[0]
    since = date.today().isoformat() if command == "today" else date.today().replace(day=1).isoformat()
    rows = db.execute("""SELECT category, SUM(amount) FROM expenses WHERE user=? AND day>=?
                         GROUP BY category ORDER BY 2 DESC""",
                      (update.effective_user.id, since)).fetchall()
    body = "\n".join(f"{c}: GHS {t:.2f}" for c, t in rows)
    total = sum(t for _, t in rows)
    await update.message.reply_text(f"{body}\nTotal: GHS {total:.2f}" if rows else "Nothing logged yet.")


async def undo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with db:
        row = db.execute("SELECT id, amount, item FROM expenses WHERE user=? ORDER BY id DESC LIMIT 1",
                         (update.effective_user.id,)).fetchone()
        if row:
            db.execute("DELETE FROM expenses WHERE id=?", (row[0],))
    await update.message.reply_text(f"Removed GHS {row[1]:.2f} - {row[2]}" if row else "Nothing to undo.")


app = Application.builder().token(os.environ["BOT_TOKEN"]).build()
app.add_handler(CommandHandler(["today", "month"], report))
app.add_handler(CommandHandler("undo", undo))
app.add_handler(MessageHandler(filters.VOICE, voice))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, typed))
app.run_polling()
