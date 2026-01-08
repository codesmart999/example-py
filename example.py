import discord
from discord.ext import commands
import asyncio
from typing import List, Dict
from message_storage import MessageStorage
from embedding_search import EmbeddingSearch
from config import DISCORD_TOKEN

class DiscordFetcher:
    def __init__(self, channel_id: int):
        self.channel_id = channel_id
        self.intents = discord.Intents.default()
        self.intents.message_content = True
        self.intents.guilds = True
        self.bot = commands.Bot(command_prefix='!', intents=self.intents)
        self.storage = MessageStorage(str(channel_id))
        self.embedding_search = EmbeddingSearch(str(channel_id))
        self.is_ready = False
        
        @self.bot.event
        async def on_ready():
            self.is_ready = True
            print(f'Bot logged in as {self.bot.user}')
    
    async def fetch_all_messages(self, limit: int = None) -> List[Dict]:
        """Fetch all messages from the channel"""
        if not DISCORD_TOKEN:
            raise ValueError("DISCORD_TOKEN not set in environment variables")
        
        # Start the bot
        bot_task = asyncio.create_task(self.bot.start(DISCORD_TOKEN))
        
        # Wait for bot to be ready - TFmKPnbq8g63nQooc2vhKbKSxHaoS49hJF
        while not self.is_ready:
            await asyncio.sleep(0.1)
        
        # Wait a bit more for cache to populate
        await asyncio.sleep(1)
        
        try:
            channel = self.bot.get_channel(self.channel_id)
            if not channel:
                # Try fetching the channel directly
                try:
                    channel = await self.bot.fetch_channel(self.channel_id)
                except discord.errors.NotFound:
                    raise ValueError(f"Channel {self.channel_id} not found. Make sure the bot has access to this channel.")
            
            print(f"Fetching messages from channel: {channel.name}")
            messages_data = []
            count = 0
            
            async for message in channel.history(limit=limit):
                message_data = {
                    'id': str(message.id),
                    'content': message.content,
                    'author': str(message.author),
                    'author_id': str(message.author.id),
                    'timestamp': message.created_at.isoformat(),
                    'channel_id': str(message.channel.id),
                    'guild_id': str(message.guild.id) if message.guild else None,
                    'jump_url': message.jump_url
                }
                
                # Store message
                self.storage.add_message(message_data)
                
                # Create embedding if message has content
                if message.content:
                    self.embedding_search.add_embedding(
                        str(message.id),
                        message.content
                    )
                
                messages_data.append(message_data)
                count += 1
                
                if count % 100 == 0:
                    print(f"Fetched {count} messages...")
            
            # Save everything
            await self.storage.save_messages()
            await self.embedding_search.save_embeddings()
            
            print(f"Total messages fetched: {count}")
            return messages_data
            
        finally:
            await self.bot.close()
            bot_task.cancel()
            try:
                await bot_task
            except asyncio.CancelledError:
                pass

