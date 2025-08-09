import sqlite3
import os
from datetime import datetime
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
    ChatMemberHandler,
)
from telegram.constants import ParseMode

# Define states for registration conversation
FULL_NAME, AGE, GRADE, SCHOOL, PHONE, USERNAME = range(6)

# Configuration
BOT_TOKEN = "8407272584:AAGYXaTTzpe-gA-HcxOyJ2TONrY92MJjEao"  # Replace with your bot token
ADMIN_ID = 1008441743 # Replace with your Telegram user ID (integer)
PAYMENT_DUE_DAY = 3  # Day of the month for payment reminders
PAYMENTS_DIR = "payments"  # Directory to store payment screenshots

# Initialize SQLite database
def init_db():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute(
        """CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            full_name TEXT,
            age INTEGER,
            grade TEXT,
            school TEXT,
            phone TEXT,
            telegram_username TEXT,
            payment_status TEXT DEFAULT 'Not Paid'
        )"""
    )
    conn.commit()
    conn.close()

# Create payments directory if it doesn't exist
if not os.path.exists(PAYMENTS_DIR):
    os.makedirs(PAYMENTS_DIR)

# Check if user is admin
def is_admin(user_id):
    return user_id == ADMIN_ID

# Start command and registration process
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    if c.fetchone():
        await update.message.reply_text("You are already registered!")
        conn.close()
        return ConversationHandler.END

    await update.message.reply_text("Let's start the registration process.\nPlease provide your full name:")
    conn.close()
    return FULL_NAME

# Registration handlers
async def get_full_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["full_name"] = update.message.text
    await update.message.reply_text("Please provide your age:")
    return AGE

async def get_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        age = int(update.message.text)
        if age < 0 or age > 120:
            await update.message.reply_text("Please enter a valid age (0-120):")
            return AGE
        context.user_data["age"] = age
        await update.message.reply_text("Please provide your grade:")
        return GRADE
    except ValueError:
        await update.message.reply_text("Please enter a valid number for age:")
        return AGE

async def get_grade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["grade"] = update.message.text
    await update.message.reply_text("Please provide your school name:")
    return SCHOOL

async def get_school(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["school"] = update.message.text
    await update.message.reply_text("Please provide your phone number:")
    return PHONE

async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["phone"] = update.message.text
    await update.message.reply_text("Please provide your Telegram username (e.g., @username):")
    return USERNAME

async def get_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.message.text
    if not username.startswith("@"):
        await update.message.reply_text("Please provide a valid Telegram username starting with @:")
        return USERNAME
    context.user_data["telegram_username"] = username

    # Save user data to database
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute(
        """INSERT INTO users (user_id, full_name, age, grade, school, phone, telegram_username, payment_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            update.effective_user.id,
            context.user_data["full_name"],
            context.user_data["age"],
            context.user_data["grade"],
            context.user_data["school"],
            context.user_data["phone"],
            context.user_data["telegram_username"],
            "Not Paid",
        ),
    )
    conn.commit()
    conn.close()

    await update.message.reply_text("Registration complete! Thank you.")
    return ConversationHandler.END

# Cancel registration
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Registration cancelled.")
    context.user_data.clear()
    return ConversationHandler.END

# Welcome new group members
async def welcome_new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for member in update.chat_member.new_chat_members:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"Welcome, {member.full_name}! Please type /start in private chat with me to register.",
        )

# List all users (admin only)
async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("You are not authorized to use this command.")
        return

    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT user_id, full_name, telegram_username FROM users")
    users = c.fetchall()
    conn.close()

    if not users:
        await update.message.reply_text("No users registered.")
        return

    message = "Registered Users:\n"
    for user in users:
        message += f"ID: {user[0]}, Name: {user[1]}, Username: {user[2]}\n"
    await update.message.reply_text(message)

# Payment status (admin only)
async def payment_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("You are not authorized to use this command.")
        return

    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT full_name, telegram_username, payment_status FROM users")
    users = c.fetchall()
    conn.close()

    if not users:
        await update.message.reply_text("No users registered.")
        return

    message = "Payment Status:\n"
    for user in users:
        message += f"Name: {user[0]}, Username: {user[1]}, Status: {user[2]}\n"
    await update.message.reply_text(message)

# Handle payment screenshot
async def handle_payment_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    if not c.fetchone():
        await update.message.reply_text("Please register first using /start.")
        conn.close()
        return

    if update.message.photo:
        photo = update.message.photo[-1]  # Get the highest resolution photo
        file = await photo.get_file()
        username = update.message.from_user.username or str(user_id)
        date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(PAYMENTS_DIR, f"{username}_{date_str}.jpg")
        await file.download_to_drive(file_path)

        # Update payment status
        c.execute("UPDATE users SET payment_status = ? WHERE user_id = ?", ("Paid", user_id))
        conn.commit()
        await update.message.reply_text("Payment screenshot received and status updated to Paid.")
    else:
        await update.message.reply_text("Please send a valid payment screenshot.")
    conn.close()

# Monthly payment reminder job
async def send_payment_reminders(context: ContextTypes.DEFAULT_TYPE):
    today = datetime.now().day
    if today != PAYMENT_DUE_DAY:
        return

    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE payment_status = ?", ("Not Paid",))
    users = c.fetchall()
    conn.close()

    for user in users:
        user_id = user[0]
        await context.bot.send_message(
            chat_id=user_id,
            text="Your monthly subscription payment is due. Please pay and send your payment screenshot here.",
        )

def main():
    # Initialize database
    init_db()

    # Create the Application
    application = Application.builder().token(BOT_TOKEN).build()

    # Conversation handler for registration
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            FULL_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_full_name)],
            AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_age)],
            GRADE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_grade)],
            SCHOOL: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_school)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone)],
            USERNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_username)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Add handlers
    application.add_handler(conv_handler)
    application.add_handler(ChatMemberHandler(welcome_new_member, ChatMemberHandler.CHAT_MEMBER))
    application.add_handler(CommandHandler("list_users", list_users))
    application.add_handler(CommandHandler("payment_status", payment_status))
    application.add_handler(MessageHandler(filters.PHOTO, handle_payment_screenshot))

    # Schedule payment reminders
    application.job_queue.run_monthly(
    send_payment_reminders,
    when=datetime.strptime("08:00", "%H:%M").time(),
    day=PAYMENT_DUE_DAY,  # Just the day number (1-31)
)

    # Start the bot
    print("Bot is running...")
    application.run_polling()

if __name__ == "__main__":
    main()