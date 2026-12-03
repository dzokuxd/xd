"""Cog: weryfikacja."""
import discord
from discord.ext import commands
from discord import app_commands
from config import CONFIG, logger
from utils.names import find_channel

class VerifyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Zweryfikuj się", style=discord.ButtonStyle.success, custom_id="easyage_verify")
    async def verify(self, interaction: discord.Interaction, button: discord.ui.Button):
        role = discord.utils.get(interaction.guild.roles, name="✅ Zweryfikowany")
        if not role:
            return await interaction.response.send_message("❌ Brak rangi Zweryfikowany. Użyj /setup.", ephemeral=True)
        if role in interaction.user.roles:
            return await interaction.response.send_message("✅ Już jesteś zweryfikowany!", ephemeral=True)
        await interaction.user.add_roles(role, reason="Weryfikacja EasyAge.pl")
        try:
            await interaction.message.delete()
        except Exception:
            pass
        await interaction.response.send_message(f"✅ Witaj {interaction.user.mention}! Masz dostęp do serwera.", ephemeral=True)
        logger.info("Zweryfikowano: %s", interaction.user.name)

class VerificationCog(commands.Cog, name="Weryfikacja"):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        ch = find_channel(member.guild, CONFIG["channels"]["verify"])
        if ch:
            e = discord.Embed(title="👋 Witaj na EasyAge.pl!",
                              description=f"Cześć {member.mention}! Kliknij przycisk poniżej aby się zweryfikować.",
                              color=0x1ABC9C)
            await ch.send(embed=e, view=VerifyView())

    @app_commands.command(name="weryfikacja", description="Wysyla przycisk weryfikacji na kanal")
    @app_commands.checks.has_permissions(administrator=True)
    async def weryfikacja(self, interaction: discord.Interaction):
        ch = find_channel(interaction.guild, CONFIG["channels"]["verify"])
        if not ch:
            return await interaction.response.send_message("Brak kanalu weryfikacji. Uzyj /setup.", ephemeral=True)
        e = discord.Embed(title="👋 Witaj na EasyAge.pl!",
                          description="Kliknij przycisk ponizej aby sie zweryfikowac.", color=0x1ABC9C)
        await ch.send(embed=e, view=VerifyView())
        await interaction.response.send_message("✅ Wyslano przycisk weryfikacji.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(VerificationCog(bot))
    bot.add_view(VerifyView())
