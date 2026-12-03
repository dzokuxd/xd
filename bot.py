"""EasyAge Bot - start."""
import asyncio
import traceback
import discord
from discord.ext import commands
from config import DISCORD_TOKEN, CONFIG, logger
from utils.database import get_db
from utils.backup import create_backup
from cogs import COGS

class EasyAgeBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.presences = True
        super().__init__(command_prefix="!", intents=intents, help_command=None)

    async def setup_hook(self):
        self.tree.on_error = self.on_tree_error
        await get_db()
        for cog in COGS:
            try:
                await self.load_extension(cog)
                logger.info("Cog OK: %s", cog)
            except Exception as e:
                logger.error("Cog FAIL %s: %s", cog, e)
        try:
            synced = await self.tree.sync()
            logger.info("Slash synced: %s", len(synced))
        except Exception as e:
            logger.error("Sync: %s", e)

    async def on_tree_error(self, interaction, error):
        logger.error("Blad komendy:\n%s", "".join(
            traceback.format_exception(type(error), error, error.__traceback__)))
        try:
            msg = f"Blad komendy: `{type(error).__name__}: {error}`"
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except Exception:
            pass

    async def on_ready(self):
        logger.info("Zalogowano: %s | serwery: %s", self.user, len(self.guilds))
        for g in self.guilds:
            try:
                await g.chunk()
            except Exception as e:
                logger.warning("Chunk %s: %s", g.name, e)
        prop = self.get_cog("Propozycje")
        if prop:
            await prop.register_views()
        act = self.get_cog("Punkty Aktywności")
        if act:
            await act.register_views()
            await act.init_presence()
        if CONFIG["backup"]["enabled"]:
            create_backup()
        await self.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="EasyAge.pl"))

async def main():
    async with EasyAgeBot() as bot:
        await bot.start(DISCORD_TOKEN)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Zatrzymano (Ctrl+C)")
