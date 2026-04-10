from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)
import requests

from config import BOT_TOKEN, BACKEND_BASE_URL


def format_bytes(num_bytes: int) -> str:
    mb = num_bytes / (1024 * 1024)
    gb = mb / 1024

    if gb >= 1:
        return f"{gb:.2f} GB"
    return f"{mb:.2f} MB"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome!\n\n"
        "/download - Start a tracked download\n"
        "/usage - Check your real download usage"
    )


async def download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📥 100 MB", callback_data="100mb")],
        [InlineKeyboardButton("📥 500 MB", callback_data="500mb")],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Choose file size:",
        reply_markup=reply_markup
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    file_key = query.data
    user_id = query.from_user.id

    try:
        response = requests.post(
            f"{BACKEND_BASE_URL}/create-download",
            params={
                "user_id": user_id,
                "file_key": file_key,
            },
            timeout=20,
        )

        response.raise_for_status()
        data = response.json()

        full_download_url = f"{BACKEND_BASE_URL}{data['download_url']}"
        file_name = data["file_name"]
        file_size_bytes = data["file_size_bytes"]

        await query.message.reply_text(
            "✅ Download session created.\n\n"
            f"File: {file_name}\n"
            f"Size: {format_bytes(file_size_bytes)}\n\n"
            f"Download here:\n{full_download_url}"
        )

    except requests.HTTPError as e:
        if e.response.status_code == 403:
            error_msg = e.response.json().get("detail", "Limit exceeded")
            await query.message.reply_text(f"🚫 {error_msg}")
        else:
            await query.message.reply_text("❌ Server error occurred.")


async def usage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id

    try:
        response = requests.get(
            f"{BACKEND_BASE_URL}/usage/{user_id}",
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()

        total_bytes = data.get("total_bytes", 0)
        downloads = data.get("downloads", [])

        if not downloads:
            await update.message.reply_text("📊 No usage found yet.")
            return

        lines = [
            f"📊 Total usage: {format_bytes(total_bytes)}",
            "",
            "Recent downloads:",
        ]

        for item in downloads[:5]:
            file_name = item["file_name"]
            bytes_sent = item["bytes_sent"]
            file_size = item["file_size_bytes"]
            status = item["status"]

            lines.append(
                f"- {file_name} | {format_bytes(bytes_sent)} / {format_bytes(file_size)} | {status}"
            )

        await update.message.reply_text("\n".join(lines))

    except requests.RequestException as e:
        await update.message.reply_text(
            f"❌ Failed to fetch usage.\nError: {e}"
        )


def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("download", download))
    app.add_handler(CommandHandler("usage", usage))
    app.add_handler(CallbackQueryHandler(button_handler))

    print("Bot running...")
    app.run_polling()


if __name__ == "__main__":
    main()

    # here above is bot.py