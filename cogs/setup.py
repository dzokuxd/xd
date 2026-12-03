"""Cog: /setup i /reset - tworzy całą strukturę serwera."""
import discord
from discord.ext import commands
from discord import app_commands
from config import CONFIG, logger
from utils.names import norm, find_channel, pretty

CATEGORIES = {
    "STATYSTYKI": [
        {"name": "📅 GILDIE: XX.XX.XX - 18:00", "type": "voice", "no_connect": True},
        {"name": "🟥 EASYAGE.PL", "type": "voice", "no_connect": True},
        {"name": "👥 Użytkownicy: 0", "type": "voice", "no_connect": True},
        {"name": "🟢 Online: 0", "type": "voice", "no_connect": True},
        {"name": "💚 Zweryfikowani: 0", "type": "voice", "no_connect": True},
    ],
    "START": [
        {"name": "👋 . powitalnia", "type": "text", "locked": False},
        {"name": "💎 . booster", "type": "text", "locked": False},
    ],
    "INFORMACJE": [
        {"name": "📢 . ogłoszenia", "type": "text", "locked": True},
        {"name": "🔧 . changelog-gildie", "type": "text", "locked": True},
        {"name": "🔧 . faq-gildie", "type": "text", "locked": True},
        {"name": "🔧 . regulamin-cuboidów", "type": "text", "locked": True},
        {"name": "📅 . plan-edycji", "type": "text", "locked": True},
        {"name": "🏆 . eventy-gildie", "type": "text", "locked": True},
        {"name": "🏆 . wyniki-eventów", "type": "text", "locked": True},
        {"name": "🆒 . propozycje-gildie", "type": "text", "locked": False, "proposals": True},
        {"name": "🌟 . propozycje-najlepsze", "type": "text", "locked": True},
        {"name": "✅ . propozycje-dodane-gildie", "type": "text", "locked": True},
    ],
    "STREFA GRACZA": [
        {"name": "💬 . chat", "type": "text", "locked": True},
        {"name": "🐸 . memy", "type": "text", "locked": True},
        {"name": "📝 . rekrutacje", "type": "text", "locked": True},
    ],
    "POMOC": [
        {"name": "📋 . podania", "type": "text", "locked": False},
        {"name": "📋 . podania-info", "type": "text", "locked": True},
        {"name": "🎈 . nagroda-dc", "type": "text", "locked": True},
        {"name": "🎁 . nagrody", "type": "text", "locked": True},
        {"name": "💎 . nagroda-booster", "type": "text", "locked": True, "boost_only": True},
        {"name": "🔇 . poczekalnia", "type": "voice", "waiting_room": True},
    ],
    "ADMINISTRACJA": [
        {"name": "🐛 . bugi", "type": "text", "locked": False, "admin_only": True},
        {"name": "📝 . notatki", "type": "text", "locked": False, "admin_only": True},
        {"name": "📊 . statystyki-serwera", "type": "text", "locked": True, "admin_only": True},
        {"name": "📋 . logi", "type": "text", "locked": True, "admin_only": True},
        {"name": "🗳️ . decyzje", "type": "text", "locked": False, "admin_only": True},
    ],
}

ROLES = [
    ("👑 Właściciel", 0xE74C3C, True),
    ("🛡️ Admin", 0xE67E22, True),
    ("⚔️ Moderator", 0x3498DB, True),
    ("🔧 Helper", 0x2ECC71, True),
    ("💎 Booster", 0xF1C40F, True),
    ("✅ Zweryfikowany", 0x1ABC9C, False),
    ("✅ Weryfikacja-MC", 0x27AE60, True),
]

class SetupCog(commands.Cog, name="Setup"):
    def __init__(self, bot):
        self.bot = bot

    def _overwrites(self, guild, ch, roles):
        everyone = guild.default_role
        ver = roles.get("✅ Zweryfikowany")
        mc = roles.get("✅ Weryfikacja-MC")
        owner = roles.get("👑 Właściciel")
        locked = ch.get("locked", False)
        ow = {everyone: discord.PermissionOverwrite(read_messages=False, connect=False, speak=False)}
        if ver:
            ow[ver] = discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=not locked, connect=True, speak=True)
        if mc:
            write = (not locked) or ch["name"] in ("💬 . chat", "🐸 . memy")
            ow[mc] = discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=write, connect=True, speak=True)
        if ch.get("no_connect"):
            for r in (ver, mc):
                if r:
                    ow[r] = discord.PermissionOverwrite(read_messages=True, connect=False, speak=False)
            for rn in CONFIG["staff_roles"]:
                r = roles.get(rn)
                if r:
                    ow[r] = discord.PermissionOverwrite(read_messages=True, connect=False, speak=False)
            if owner:
                ow[owner] = discord.PermissionOverwrite(administrator=True)
            return ow
        if ch.get("waiting_room"):
            if ver:
                ow[ver] = discord.PermissionOverwrite(connect=True, speak=False, stream=False)
            if mc:
                ow[mc] = discord.PermissionOverwrite(connect=True, speak=False, stream=False)
            for rn in CONFIG["admin_roles"]:
                r = roles.get(rn)
                if r:
                    ow[r] = discord.PermissionOverwrite(connect=True, speak=True, move_members=True)
        elif ch.get("admin_only"):
            for rn in ("✅ Zweryfikowany", "✅ Weryfikacja-MC", "💎 Booster"):
                r = roles.get(rn)
                if r:
                    ow[r] = discord.PermissionOverwrite(read_messages=False, connect=False, speak=False)
            for rn in CONFIG["admin_roles"]:
                r = roles.get(rn)
                if r:
                    ow[r] = discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=not locked, connect=True, speak=True)
        elif ch.get("boost_only"):
            for rn in ("✅ Zweryfikowany", "✅ Weryfikacja-MC"):
                r = roles.get(rn)
                if r:
                    ow[r] = discord.PermissionOverwrite(read_messages=False, connect=False, speak=False)
            for rn in CONFIG["staff_roles"]:
                r = roles.get(rn)
                if r:
                    ow[r] = discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=False, connect=True, speak=True)
        elif ch.get("proposals"):
            if ver:
                ow[ver] = discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=True)
            if mc:
                ow[mc] = discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=True)
        else:
            for rn in CONFIG["staff_roles"]:
                r = roles.get(rn)
                if r:
                    ow[r] = discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=False, connect=True, speak=True)
        if owner:
            ow[owner] = discord.PermissionOverwrite(administrator=True)
        return ow

    @app_commands.command(name="setup", description="Tworzy całą strukturę serwera EasyAge.pl")
    @app_commands.checks.has_permissions(administrator=True)
    async def setup(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        guild = interaction.guild
        roles = {}
        for name, color, hoist in ROLES:
            r = discord.utils.get(guild.roles, name=name)
            if not r:
                r = await guild.create_role(name=name, color=discord.Color(color), hoist=hoist, reason="EasyAge setup")
            roles[name] = r
        base = guild.default_role.permissions
        base.update(view_channel=False, send_messages=False, connect=False, speak=False,
                    read_message_history=True, add_reactions=True, use_application_commands=True,
                    embed_links=True, attach_files=True, use_external_emojis=True)
        await guild.default_role.edit(permissions=base)
        vc = find_channel(guild, CONFIG["channels"]["verify"])
        if not vc:
            vc = await guild.create_text_channel(name=pretty(CONFIG["channels"]["verify"], False), overwrites={
                guild.default_role: discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=False),
                guild.me: discord.PermissionOverwrite(read_messages=True, read_message_history=True, send_messages=True, manage_messages=True)})
        from cogs.verification import VerifyView
        await vc.send(embed=discord.Embed(title="👋 Witaj na EasyAge.pl!",
                      description="Kliknij przycisk poniżej aby się zweryfikować.", color=0x1ABC9C), view=VerifyView())
        vtarget = pretty(CONFIG["channels"]["verify"], False)
        if vc.name != vtarget:
            try:
                await vc.edit(name=vtarget, reason="Nowa nazwa EasyAge")
            except Exception:
                pass
        for cat_name, channels in CATEGORIES.items():
            cat = discord.utils.get(guild.categories, name=f". {cat_name} .")
            if not cat:
                cat = await guild.create_category(name=f". {cat_name} .")
            for ch in channels:
                target = pretty(ch["name"], ch["type"] == "voice")
                exists = next((c for c in cat.channels if norm(c.name) == norm(ch["name"])), None)
                if exists:
                    if ch.get("no_connect") and not isinstance(exists, discord.VoiceChannel):
                        try:
                            await exists.delete(reason="Konwersja statystyk na kanal glosowy")
                        except Exception:
                            pass
                        exists = None
                    elif exists.name != target:
                        try:
                            await exists.edit(name=target, reason="Nowa nazwa EasyAge")
                            logger.info("Rename: %s -> %s", exists.name, target)
                        except Exception:
                            pass
                        continue
                    else:
                        continue
                ow = self._overwrites(guild, ch, roles)
                if ch["type"] == "voice":
                    await guild.create_voice_channel(name=pretty(ch["name"], True), category=cat, overwrites=ow)
                else:
                    await guild.create_text_channel(name=pretty(ch["name"], False), category=cat, overwrites=ow)
        rewards = find_channel(guild, CONFIG["channels"]["rewards"])
        if rewards:
            from utils.embeds import build_rewards_info_embed, build_ranking_embed
            from utils.database import get_db
            db = await get_db()
            m1 = await rewards.send(embed=build_rewards_info_embed())
            await db.set_bot_message("rewards_info", str(guild.id), str(rewards.id), str(m1.id))
            top = await db.top_points(10)
            m2 = await rewards.send(embed=build_ranking_embed(top, guild))
            await db.set_bot_message("ranking", str(guild.id), str(rewards.id), str(m2.id))
        help_cog = self.bot.get_cog("System Pomocy")
        if help_cog:
            await help_cog.sync_help_channels(guild)
        await interaction.followup.send("✅ Serwer EasyAge.pl skonfigurowany!", ephemeral=True)
        logger.info("Setup wykonany na %s", guild.name)

    @app_commands.command(name="reset", description="Usuwa strukturę stworzoną przez bota")
    @app_commands.checks.has_permissions(administrator=True)
    async def reset(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        guild = interaction.guild
        rp = guild.default_role.permissions
        rp.update(view_channel=True, send_messages=True, connect=True, speak=True,
                  read_message_history=True, add_reactions=True, use_application_commands=True)
        await guild.default_role.edit(permissions=rp)
        for name, _, _ in ROLES:
            r = discord.utils.get(guild.roles, name=name)
            if r:
                await r.delete()
        for cat_name in CATEGORIES:
            cat = discord.utils.get(guild.categories, name=f". {cat_name} .")
            if cat:
                await cat.delete()
        vc = discord.utils.get(guild.text_channels, name=CONFIG["channels"]["verify"])
        if vc:
            await vc.delete()
        await interaction.followup.send("🗑️ Usunięto. Użyj /setup aby stworzyć od nowa.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(SetupCog(bot))
