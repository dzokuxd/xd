"""Cog: statystyki co 3 min."""
import discord
from discord.ext import commands, tasks
from config import CONFIG, logger
from utils.names import norm, clean

class StatsCog(commands.Cog, name="Statystyki"):
    def __init__(self, bot):
        self.bot = bot
        self.loop.change_interval(minutes=CONFIG["stats"]["update_interval_minutes"])
        self.loop.start()

    def cog_unload(self):
        self.loop.cancel()

    async def update(self, guild):
        cat = discord.utils.get(guild.categories, name=". STATYSTYKI .")
        if not cat:
            return
        ver = discord.utils.get(guild.roles, name="✅ Zweryfikowany")
        mapping = {
            "Użytkownicy": f"👥→Użytkownicy: {guild.member_count or 0}",
            "Online": f"🟢→Online: {sum(1 for m in guild.members if m.status != discord.Status.offline)}",
            "Zweryfikowani": f"💚→Zweryfikowani: {len(ver.members) if ver else 0}",
        }
        for ch in cat.channels:
            for key, new in mapping.items():
                if norm(key) in norm(ch.name) and norm(ch.name) != norm(new):
                    try:
                        await ch.edit(name=new, reason="Statystyki EasyAge")
                    except discord.HTTPException as e:
                        logger.warning("Stats edit %s: %s", ch.name, e)
                    break

    @tasks.loop(minutes=3)
    async def loop(self):
        for g in self.bot.guilds:
            try:
                await self.update(g)
            except Exception as e:
                logger.error("Stats loop: %s", e)

    @loop.before_loop
    async def before(self):
        await self.bot.wait_until_ready()

    @commands.Cog.listener()
    async def on_member_join(self, m):
        await self.update(m.guild)

    @commands.Cog.listener()
    async def on_member_remove(self, m):
        await self.update(m.guild)

async def setup(bot):
    await bot.add_cog(StatsCog(bot))
