#!/usr/bin/env python3
"""Script to create Telegram session for VEKTOR Bot."""

import asyncio
import os
import sys

from telethon import TelegramClient

API_ID = os.getenv('TELEGRAM_API_ID', '2040')
API_HASH = os.getenv('TELEGRAM_API_HASH', 'b18441a1ff607e10a989891a5462e627')
PHONE = os.getenv('TELEGRAM_PHONE', '+79047968320')
SESSION_NAME = 'vektor_session'


async def main():
    print(f'Creating Telegram session...')
    print(f'API ID: {API_ID}')
    print(f'Phone: {PHONE}')
    
    client = TelegramClient(SESSION_NAME, int(API_ID), API_HASH)
    
    await client.start(phone=PHONE)
    
    me = await client.get_me()
    print(f'Logged in as: {me.first_name} {me.last_name or ""} (@{me.username})')
    print(f'Session file created: {SESSION_NAME}.session')
    
    await client.disconnect()


if __name__ == '__main__':
    asyncio.run(main())
