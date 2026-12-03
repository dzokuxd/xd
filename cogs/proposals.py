"""Cog: propozycje 3-etapowe + punkty."""
import asyncio
import discord
from discord.ext import commands
from config import CONFIG, logger
from utils.names import norm, find_channel
from utils.database import get_db
from utils.embeds import build_proposal_embed

def build_view(p):
    v = discord.ui.View(timeout=None)
    pid = p["id"]
    total = p["votes_for"] + p["votes_against"]
    pct = (p["votes_for"] / total * 100) if total else 0
    th = CONFIG["proposals"]
    met = total >= th["threshold_votes"] and pct >= th["threshold_percent"]
    if p["status"] in ("nowa", "w_dyskusji"):
        v.add_item(PB(pid, "for", "Za", discord.ButtonStyle.success))
        v.add_item(PB(pid, "against", "Przeciw", discord.ButtonStyle.danger))
    if p["status"] == "w_dyskusji":
        v.add_item(PB(pid, "disc", "Dyskusja", discord.ButtonStyle.secondary))
        if met:
            v.add_item(PB(pid, "accept", "✅ Zaakceptuj", discord.ButtonStyle.success))
            v.add_item(PB(pid, "reject", "❌ Odrzuć", discord.ButtonStyle.danger))
    if p["status"] in ("zaakceptowana", "dodana") and p.get("thread_id"):
        v.add_item(PB(pid, "disc", "Dyskusja", discord.ButtonStyle.secondary))
    return v

class PB(discord.ui.Button):
    def __init__(self, pid, action, label, style):
        super().__init__(label=label, style=style, custom_id=f"prop:{pid}:{action}")
        self.pid = pid
        self.action = action

    async def callback(self, interaction: discord.Interaction):
        cog = interaction.client.get_cog("Propozycje")
        await cog.handle_button(interaction, self.pid, self.action)

class ProposalsCog(commands.Cog, name="Propozycje"):
    def __init__(self, bot):
        self.bot = bot

    async def register_views(self):
        db = await get_db()
        for p in await db.all_proposals():
            if p["status"] != "odrzucona":
                self.bot.add_view(build_view(p))

    async def _points(self, guild, uid, key, reason):
        cog = self.bot.get_cog("Punkty Aktywności")
        if cog:
            await cog.add_points(uid, CONFIG["activity_points"][key], reason, str(guild.id))

    async def handle_button(self, interaction, pid, action):
        db = await get_db()
        p = await db.get_proposal(pid)
        if not p:
            return await interaction.response.send_message("❌ Nie znaleziono propozycji.", ephemeral=True)
        if action in ("for", "against"):
            if p["status"] not in ("nowa", "w_dyskusji"):
                return await interaction.response.send_message("ℹ️ Głosowanie zakończone.", ephemeral=True)
            uid = str(interaction.user.id)
            old = await db.get_vote(pid, uid)
            if old == action:
                return await interaction.response.send_message("ℹ️ Już tak głosowałeś.", ephemeral=True)
            await db.set_vote(pid, uid, action)
            if not old and uid != p["author_id"]:
                await self._points(interaction.guild, uid, "proposal_vote", "Głos na propozycję")
            p = await db.get_proposal(pid)
            await interaction.message.edit(embed=build_proposal_embed(p, interaction.guild), view=build_view(p))
            await interaction.response.defer()
            if p["status"] == "nowa":
                total = p["votes_for"] + p["votes_against"]
                pct = (p["votes_for"] / total * 100) if total else 0
                th = CONFIG["proposals"]
                if total >= th["threshold_votes"] and pct >= th["threshold_percent"]:
                    await self._promote(interaction.guild, p)
        elif action == "disc":
            t = interaction.guild.get_thread(int(p["thread_id"])) if p.get("thread_id") else None
            if t:
                await interaction.response.send_message(f"💬 Dyskusja: {t.mention}", ephemeral=True)
            else:
                await interaction.response.send_message("❌ Brak wątku dyskusji.", ephemeral=True)
        elif action in ("accept", "reject"):
            if not any(r.name in CONFIG["admin_roles"] for r in interaction.user.roles):
                return await interaction.response.send_message("❌ Tylko administracja.", ephemeral=True)
            if p["status"] != "w_dyskusji":
                return await interaction.response.send_message("❌ Zły status.", ephemeral=True)
            if action == "accept":
                await db.set_proposal_status(pid, "zaakceptowana", str(interaction.user.id))
                await self._points(interaction.guild, p["author_id"], "proposal_accepted", "Zaakceptowana propozycja")
                ch = find_channel(interaction.guild, CONFIG["proposals"]["channels"]["added"])
                p2 = await db.get_proposal(pid)
                if ch:
                    await ch.send(embed=build_proposal_embed(p2, interaction.guild), view=build_view(p2))
                await interaction.message.delete()
                await interaction.response.send_message(f"✅ {pid} zaakceptowana!", ephemeral=True)
            else:
                await db.set_proposal_status(pid, "odrzucona", str(interaction.user.id))
                p2 = await db.get_proposal(pid)
                await interaction.message.edit(embed=build_proposal_embed(p2, interaction.guild), view=build_view(p2))
                await interaction.response.send_message(f"🗑️ {pid} odrzucona, znika za 10s.", ephemeral=True)
                await asyncio.sleep(10)
                try:
                    await interaction.message.delete()
                except Exception:
                    pass
            if p.get("thread_id"):
                t = interaction.guild.get_thread(int(p["thread_id"]))
                if t:
                    try:
                        await t.delete()
                    except Exception:
                        pass

    async def _promote(self, guild, p):
        db = await get_db()
        await db.set_proposal_status(p["id"], "w_dyskusji")
        ch = find_channel(guild, CONFIG["proposals"]["channels"]["best"])
        if not ch:
            return
        p2 = await db.get_proposal(p["id"])
        msg = await ch.send(embed=build_proposal_embed(p2, guild), view=build_view(p2))
        try:
            thread = await msg.create_thread(name=f"💬 Dyskusja {p['id']}")
            await db.set_proposal_thread(p["id"], str(thread.id), str(msg.id), str(ch.id))
            await thread.send(f"📢 Dyskusja propozycji **{p['id']}**\n\n{p['content']}\n\nKultura wypowiedzi obowiązuje! 😊")
        except Exception as e:
            logger.error("Thread: %s", e)
        logger.info("Propozycja %s -> dyskusja", p["id"])

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        if norm(message.channel.name) == norm(CONFIG["proposals"]["channels"]["proposals"]):
            if not any(r.name in CONFIG["verified_roles"] for r in message.author.roles):
                return
            if not message.content or message.content.startswith(("!", "/")):
                return
            db = await get_db()
            num = await db.next_proposal_number()
            pid = f"PROP-{num:04d}"
            await db.create_proposal(pid, str(message.author.id), message.content)
            try:
                await message.delete()
            except Exception:
                pass
            p = await db.get_proposal(pid)
            await message.channel.send(embed=build_proposal_embed(p, message.guild), view=build_view(p))
            self.bot.add_view(build_view(p))
            logger.info("Nowa propozycja %s", pid)
            return
        if isinstance(message.channel, discord.Thread) and message.channel.name.startswith("💬 Dyskusja PROP-"):
            pid = message.channel.name.replace("💬 Dyskusja ", "")
            db = await get_db()
            p = await db.get_proposal(pid)
            if p and str(message.author.id) != p["author_id"]:
                cnt = await db.comment_count(str(message.author.id), pid)
                if cnt < CONFIG["activity_points"]["proposal_comment_max_per_user"]:
                    await db.inc_comment(str(message.author.id), pid)
                    await self._points(message.guild, str(message.author.id), "proposal_comment", "Komentarz w dyskusji")

async def setup(bot):
    await bot.add_cog(ProposalsCog(bot))
