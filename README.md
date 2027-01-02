
# voice-note-expense-tracker
Keeping track of spending is easier when you can just say it. Send this Telegram bot a voice note or a message like "spent 40 cedis on waakye" and it logs the amount, works out a category and keeps a running total in Ghana cedis.

Status: early days. Typed messages work in Telegram: voice notes works perfectly fine.

# What it does

Takes voice notes or typed messages, in English
Sorts expenses into Food, Transport, Airtime & Data, Bills, Health or Other
Turns speech into text on your own computer, with no paid API
Saves everything in a local SQLite file, expenses.db

# Command	What you get
/today	Today's total by category
/month	This month's total by category
/undo	Removes your last saved expense (one at a time)
/delete Erase all your expense
/help   How to use the bot
