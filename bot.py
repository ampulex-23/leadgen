"""
Telegram Bot for LeadGen notifications.
Handles /start command and shows chat_id.
"""

import os
import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    chat_id = update.effective_chat.id
    user = update.effective_user
    
    await update.message.reply_text(
        f'👋 Привет, {user.first_name}!\n\n'
        f'🤖 Это бот системы LeadGen для уведомлений о горячих лидах.\n\n'
        f'📋 Ваш Chat ID: `{chat_id}`\n\n'
        f'Передайте этот ID администратору для настройки уведомлений.',
        parse_mode='Markdown'
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    await update.message.reply_text(
        '🔧 *Команды бота:*\n\n'
        '/start - Получить ваш Chat ID\n'
        '/help - Показать справку\n'
        '/status - Статус системы\n\n'
        '📬 Бот будет присылать уведомления о новых горячих лидах автоматически.',
        parse_mode='Markdown'
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command."""
    await update.message.reply_text(
        '✅ *Статус системы LeadGen:*\n\n'
        '🟢 Бот активен\n'
        '🟢 Система работает\n\n'
        'Уведомления о горячих лидах будут приходить автоматически.',
        parse_mode='Markdown'
    )


def main():
    """Start the bot."""
    import sys
    
    if not BOT_TOKEN:
        print('ERROR: TELEGRAM_BOT_TOKEN not set', flush=True)
        sys.exit(1)
    
    print(f'Starting Telegram bot with token: {BOT_TOKEN[:20]}...', flush=True)
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('help', help_command))
    app.add_handler(CommandHandler('status', status))
    
    print('Bot is running. Waiting for messages...', flush=True)
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == '__main__':
    main()
