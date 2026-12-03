"""Cog: komendy administracyjne."""
import discord
from discord.ext import commands
from discord import app_commands
from typing import Optional
from config import CONFIG, reload_config, logger
from utils.database import get_db
from utils.names import clean
from utils.backup import create_backup, list_backups, restore_backup

class AdminCog(commands.Cog, name="Administracja"):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="pomoc-sync", description="Synchronizuj kanały pomocy")
    @app_commands.checks.has_permissions(administrator=True)
    async def pomoc_sync(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        cog = self.bot.get_cog("System Pomocy")
        if cog:
            await cog.sync_help_channels(interaction.guild)
        await interaction.followup.send("✅ Zsynchronizowano.", ephemeral=True)

    @app_commands.command(name="propozycja-lista", description="Lista propozycji")
    @app_commands.checks.has_permissions(administrator=True)
    async def prop_lista(self, interaction: discord.Interaction, status: Optional[str] = None):
        await interaction.response.defer(ephemeral=True)
        db = await get_db()
        props = await db.all_proposals(status)
        e = discord.Embed(title=f"📋 Propozycje ({len(props)})", color=0x3498DB)
        for p in props[:10]:
            e.add_field(name=p["id"], value=f"{p['content'][:60]} | {p['status']} | {p['votes_for']}/{p['votes_against']}", inline=False)
        await interaction.followup.send(embed=e, ephemeral=True)

    @app_commands.command(name="propozycja-usun", description="Usuń propozycję")
    @app_commands.checks.has_permissions(administrator=True)
    async def prop_usun(self, interaction: discord.Interaction, proposal_id: str):
        db = await get_db()
        if not await db.get_proposal(proposal_id):
            return await interaction.response.send_message("❌ Nie znaleziono.", ephemeral=True)
        await db.delete_proposal(proposal_id)
        await interaction.response.send_message(f"🗑️ {proposal_id} usunięta.", ephemeral=True)

    @app_commands.command(name="backup", description="Backup bazy")
    @app_commands.checks.has_permissions(administrator=True)
    async def backup(self, interaction: discord.Interaction):
        p = create_backup()
        await interaction.response.send_message(f"✅ Backup: {p.name if p else 'brak bazy'}", ephemeral=True)

    @app_commands.command(name="backup-lista", description="Lista backupów")
    @app_commands.checks.has_permissions(administrator=True)
    async def backup_lista(self, interaction: discord.Interaction):
        bs = list_backups()
        e = discord.Embed(title="📦 Backupy", color=0x3498DB)
        for i, b in enumerate(bs[:10], 1):
            e.add_field(name=f"{i}. {b.name}", value=f"{b.stat().st_size/1024:.1f} KB", inline=False)
        await interaction.response.send_message(embed=e, ephemeral=True)

    @app_commands.command(name="backup-przywroc", description="Przywróć backup")
    @app_commands.checks.has_permissions(administrator=True)
    async def backup_przywroc(self, interaction: discord.Interaction, numer: int):
        bs = list_backups()
        if numer < 1 or numer > len(bs):
            return await interaction.response.send_message("❌ Zły numer.", ephemeral=True)
        restore_backup(bs[numer - 1])
        await interaction.response.send_message("✅ Przywrócono. Zrestartuj bota.", ephemeral=True)

    @app_commands.command(name="reload-config", description="Przeładuj config.json")
    @app_commands.checks.has_permissions(administrator=True)
    async def reload_cfg(self, interaction: discord.Interaction):
        reload_config()
        await interaction.response.send_message("✅ Config przeładowany.", ephemeral=True)

    @app_commands.command(name="help", description="Lista komend")
    async def help_cmd(self, interaction: discord.Interaction):
        e = discord.Embed(title="📚 Komendy EasyAge Bot", color=0x1ABC9C)
        for c in self.bot.tree.get_commands():
            e.add_field(name=f"/{c.name}", value=c.description or "-", inline=False)
        await interaction.response.send_message(embed=e, ephemeral=True)

    @app_commands.command(name="fix-names", description="Usuwa podwojne myslniki z nazw kanalow")
    @app_commands.checks.has_permissions(administrator=True)
    async def fix_names(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        changed = 0
        for ch in interaction.guild.channels:
            if isinstance(ch, (discord.TextChannel, discord.VoiceChannel)):
                new = clean(ch.name)
                if new and new != ch.name:
                    try:
                        await ch.edit(name=new, reason="Fix nazw EasyAge")
                        changed += 1
                    except Exception:
                        pass
        await interaction.followup.send(f"✅ Poprawiono nazwy: {changed} kanalow.", ephemeral=True)

    @app_commands.command(name="fix-perms", description="Naprawia widocznosc tresci kanalow")
    @app_commands.checks.has_permissions(administrator=True)
    async def fix_perms(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        guild = interaction.guild
        base = guild.default_role.permissions
        base.update(view_channel=False, send_messages=False, connect=False, speak=False,
                    read_message_history=True, add_reactions=True, use_application_commands=True,
                    embed_links=True, attach_files=True, use_external_emojis=True)
        await guild.default_role.edit(permissions=base)
        changed = 0
        for ch in guild.channels:
            if isinstance(ch, discord.CategoryChannel):
                continue
            ow = ch.overwrites
            updates = {}
            for target, perm in ow.items():
                if perm.read_messages is True and perm.read_message_history is not True:
                    perm.read_message_history = True
                    updates[target] = perm
            if updates:
                try:
                    await ch.edit(overwrites={**ow, **updates}, reason="Fix historii EasyAge")
                    changed += 1
                except Exception:
                    pass
        await interaction.followup.send(f"✅ Naprawiono historie w {changed} kanalach.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(AdminCog(bot))
