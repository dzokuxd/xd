"""Cog: dynamiczne kanały pomocy adminów online (głosowe)."""
import asyncio
import discord
from discord.ext import commands, tasks
from config import CONFIG, logger

class HelpSystemCog(commands.Cog, name="System Pomocy"):
    def __init__(self, bot):
        self.bot = bot
        self.timers = {}
        self.sync_loop.start()

    def cog_unload(self):
        self.sync_loop.cancel()

    @tasks.loop(seconds=60)
    async def sync_loop(self):
        for g in self.bot.guilds:
            try:
                await self.sync_help_channels(g)
            except Exception as e:
                logger.error("Help sync: %s", e)

    @sync_loop.before_loop
    async def before_sync(self):
        await self.bot.wait_until_ready()

    def _online_admins(self, guild):
        names = CONFIG["admin_roles"]
        return [m for m in guild.members if not m.bot and m.status != discord.Status.offline
                and any(r.name in names for r in m.roles)]

    async def sync_help_channels(self, guild):
        gid = guild.id
        if gid in self.timers:
            self.timers[gid].cancel()

        async def do_sync():
            cat = discord.utils.get(guild.categories, name=CONFIG["help_system"]["category_name"])
            if not cat:
                self.timers.pop(gid, None)
                return
            suffix = CONFIG["help_system"]["channel_suffix"]
            admins = self._online_admins(guild)
            existing = [c for c in cat.channels if c.name.endswith(suffix)]
            mapped = set()
            for ch in existing:
                for a in admins:
                    if ch.overwrites_for(a).connect is True:
                        mapped.add(a.id)
                        break
            for a in admins:
                if a.id in mapped:
                    continue
                name = f"{a.display_name.lower().replace(' ', '-')}{suffix}"
                ow = {
                    guild.default_role: discord.PermissionOverwrite(connect=False, read_messages=False),
                    a: discord.PermissionOverwrite(connect=True, speak=True, read_messages=True),
                    guild.me: discord.PermissionOverwrite(connect=True, speak=True, read_messages=True),
                }
                for rn in ("✅ Zweryfikowany", "✅ Weryfikacja-MC"):
                    r = discord.utils.get(guild.roles, name=rn)
                    if r:
                        ow[r] = discord.PermissionOverwrite(connect=True, speak=True, read_messages=True)
                ch = await guild.create_voice_channel(name=name, category=cat, overwrites=ow,
                                                      reason=f"Pomoc {a.display_name}")
                logger.info("Kanał pomocy+: %s", name)
                await asyncio.sleep(1)
            for ch in existing:
                if not any(ch.overwrites_for(a).connect is True for a in admins):
                    await ch.delete(reason="Admin offline")
                    logger.info("Kanał pomocy-: %s", ch.name)
                    await asyncio.sleep(1)
            self.timers.pop(gid, None)

        self.timers[gid] = asyncio.get_event_loop().call_later(
            CONFIG["help_system"]["debounce_seconds"], lambda: asyncio.create_task(do_sync()))

    @commands.Cog.listener()
    async def on_presence_update(self, before, after):
        if before.status == after.status:
            return
        if any(r.name in CONFIG["admin_roles"] for r in after.roles):
            await self.sync_help_channels(after.guild)

    @commands.Cog.listener()
    async def on_ready(self):
        for g in self.bot.guilds:
            await self.sync_help_channels(g)

async def setup(bot):
    await bot.add_cog(HelpSystemCog(bot))
