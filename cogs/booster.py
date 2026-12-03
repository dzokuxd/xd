"""Cog: auto booster."""
import discord
from discord.ext import commands
from config import CONFIG, logger
from utils.names import find_channel

class BoosterCog(commands.Cog, name="Booster"):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if before.premium_since == after.premium_since:
            return
        role = discord.utils.get(after.guild.roles, name="💎 Booster")
        if not role:
            return
        ch = find_channel(after.guild, CONFIG["channels"]["booster"])
        if after.premium_since:
            if role not in after.roles:
                await after.add_roles(role, reason="Boost serwera")
                if ch:
                    await ch.send(f"🎉 Dziękujemy {after.mention} za boosta! Ranga **💎 Booster** nadana.")
                logger.info("Booster+: %s", after.name)
        else:
            if role in after.roles:
                await after.remove_roles(role, reason="Boost wygasł")
                if ch:
                    await ch.send(f"😢 {after.mention} przestał boostować. Ranga zdjęta.")
                logger.info("Booster-: %s", after.name)

async def setup(bot):
    await bot.add_cog(BoosterCog(bot))
