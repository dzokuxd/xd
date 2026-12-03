"""Cog: punkty, ankiety, konkursy, ranking TOP10."""
import time, random
import discord
from discord.ext import commands, tasks
from discord import app_commands
from datetime import datetime
from config import CONFIG, logger
from utils.database import get_db
from utils.embeds import build_ranking_embed, build_rewards_info_embed
from utils.names import norm, find_channel

def _get(r, k, d=None):
    try: return r[k]
    except Exception: return d

def _rate(member):
    c = CONFIG["activity_points"]
    return c["daily_online_booster"] if any(r.name == "💎 Booster" for r in member.roles) else c["daily_online"]

def _poll_bar(pct):
    filled = round(min(max(pct, 0), 100) / 10)
    return "■" * filled + "□" * (10 - filled)

def build_poll_embed(row, yes, no, guild):
    total = yes + no
    ended = bool(_get(row, "ended_at"))
    yp = round(yes / total * 100) if total else 0
    np_ = 100 - yp if total else 0
    winner = 0
    if ended and total: winner = 1 if yes > no else (2 if no > yes else 0)
    opt_y, opt_n = _get(row, "opt_yes"), _get(row, "opt_no")
    name_y = f"1. TAK — {opt_y}" if opt_y else "1. TAK"
    name_n = f"2. NIE — {opt_n}" if opt_n else "2. NIE"
    pct_y = f"**{yp}%**" if winner == 1 else f"{yp}%"
    pct_n = f"**{np_}%**" if winner == 2 else f"{np_}%"
    val_y = f"{_poll_bar(yp)} {pct_y} • {yes} głosów" + (" 🏆" if winner == 1 else "")
    val_n = f"{_poll_bar(np_)} {pct_n} • {no} głosów" + (" 🏆" if winner == 2 else "")
    creator = guild.get_member(int(row["creator"])) if (_get(row, "creator") and guild) else None
    author = "Ankieta zakończona" if ended else "Ankieta aktywna"
    if creator: author += f" · @{creator.display_name}"
    e = discord.Embed(title=_get(row, "question", "Ankieta"), color=0x1ABC9C if ended else 0x3498DB)
    e.set_author(name=author)
    e.add_field(name=name_y, value=val_y, inline=False)
    e.add_field(name=name_n, value=val_n, inline=False)
    footer = f"Głosowanie {'zakończone' if ended else 'trwa'} • łącznie {total} głosów · ID `{_get(row, 'id')}`"
    if not ended and _get(row, "end_at"): footer += f" • koniec <t:{int(_get(row, 'end_at'))}:R>"
    e.set_footer(text=footer)
    return e

def _contest_bar(filled, slots, segments=10):
    f = round(filled / slots * segments) if slots else 0
    return "🟨" * f + "⬜" * (segments - f)

def build_contest_embed(row, count, winners, guild):
    ended = bool(row["finished"]) or bool(_get(row, "ended_at"))
    prize = _get(row, "prize") or "Nagroda"
    slots = row["winners_count"]
    lines = [f"{'✔️' if i < len(winners) else '➖'} {prize}" for i in range(slots)]
    block = "```\n" + "\n".join(lines) + "\n```"
    desc = block if ended else f"{row['description']}\n\n{block}\nKliknij **🎉 Biorę udział!** aby dołączyć do losowania."
    e = discord.Embed(title="🎉 Konkurs zakończony!" if ended else "🎉 Konkurs!", description=desc, color=0xE74C3C)
    if guild and guild.icon: e.set_thumbnail(url=guild.icon.url)
    creator = guild.get_member(int(row["creator"])) if (_get(row, "creator") and guild) else None
    e.add_field(name="Utworzony przez:", value=creator.mention if creator else "—", inline=True)
    if ended:
        e.add_field(name="Zakończony:", value=f"<t:{int(_get(row, 'ended_at') or time.time())}:R>", inline=True)
        e.add_field(name="Zwycięzcy:", value="\n".join(f"{prize}: <@{w}>" for w in winners) if winners else "Brak uczestników.", inline=False)
    else:
        e.add_field(name="Kończy się:", value=f"<t:{int(row['end_at'])}:R>", inline=True)
        e.add_field(name="Uczestnicy:", value=str(count), inline=True)
    e.add_field(name="\u200b", value=_contest_bar(len(winners) if ended else 0, slots), inline=False)
    foot = f"EasyAge | Bot • {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    if guild: e.set_footer(text=foot, icon_url=guild.me.display_avatar.url)
    else: e.set_footer(text=foot)
    return e

class PollButton(discord.ui.Button):
    def __init__(self, poll_id, vote, label, style):
        super().__init__(label=label, style=style, custom_id=f"poll:{poll_id}:{vote}")
        self.poll_id = poll_id; self.vote = vote
    async def callback(self, interaction):
        await interaction.client.get_cog("Punkty Aktywności").poll_vote(interaction, self.poll_id, self.vote)

class ContestButton(discord.ui.Button):
    def __init__(self, cid):
        super().__init__(label="🎉 Biorę udział!", style=discord.ButtonStyle.primary, custom_id=f"contest:{cid}:join")
        self.cid = cid
    async def callback(self, interaction):
        await interaction.client.get_cog("Punkty Aktywności").contest_join(interaction, self.cid)

class ActivityPointsCog(commands.Cog, name="Punkty Aktywności"):
    def __init__(self, bot):
        self.bot = bot
        self.flush_loop.start(); self.contest_loop.start(); self.poll_loop.start()
        self.ranking_loop.start()
        self.ranking_loop.change_interval(minutes=CONFIG["activity_points"].get("ranking_update_minutes", 10))

    def cog_unload(self):
        self.flush_loop.cancel(); self.contest_loop.cancel(); self.poll_loop.cancel(); self.ranking_loop.cancel()

    async def add_points(self, uid, pts, reason, guild=None):
        db = await get_db(); await db.add_points(uid, guild, pts, reason)
        logger.info("+%s pkt %s: %s", pts, uid, reason)

    async def register_views(self):
        db = await get_db()
        for p in await db.all_polls():
            if not _get(p, "ended_at"):
                v = discord.ui.View(timeout=None)
                v.add_item(PollButton(p["id"], "yes", "TAK", discord.ButtonStyle.success))
                v.add_item(PollButton(p["id"], "no", "NIE", discord.ButtonStyle.danger))
                self.bot.add_view(v)
        for c in await db.all_active_contests():
            v = discord.ui.View(timeout=None); v.add_item(ContestButton(c["id"])); self.bot.add_view(v)

    async def init_presence(self):
        db = await get_db(); now = time.time()
        for g in self.bot.guilds:
            for m in g.members:
                if not m.bot and m.status != discord.Status.offline:
                    if not await db.get_session(str(m.id), str(g.id)):
                        await db.start_session(str(m.id), str(g.id), now)

    @commands.Cog.listener()
    async def on_presence_update(self, before: discord.Member, after: discord.Member):
        if after.bot: return
        db = await get_db(); uid, gid = str(after.id), str(after.guild.id)
        if before.status == discord.Status.offline and after.status != discord.Status.offline:
            await db.start_session(uid, gid, time.time())
        elif before.status != discord.Status.offline and after.status == discord.Status.offline:
            await self._flush_member(after); await db.end_session(uid, gid)

    async def _flush_member(self, member):
        db = await get_db()
        s = await db.get_session(str(member.id), str(member.guild.id))
        if not s: return
        elapsed = time.time() - s["since"] - s["awarded_seconds"]
        rate = _rate(member)
        pts = int(elapsed / 86400 * rate)
        if pts > 0:
            await self.add_points(str(member.id), pts, f"Czas online ({elapsed/3600:.1f}h)", str(member.guild.id))
            await db.update_awarded(str(member.id), str(member.guild.id), s["awarded_seconds"] + pts * 86400 / rate)

    @tasks.loop(minutes=15)
    async def flush_loop(self):
        for g in self.bot.guilds:
            for m in g.members:
                if not m.bot and m.status != discord.Status.offline:
                    try: await self._flush_member(m)
                    except Exception as e: logger.error("Flush: %s", e)

    @tasks.loop(seconds=30)
    async def contest_loop(self):
        db = await get_db()
        for c in await db.due_contests(time.time()):
            await self._finish_contest(c)

    @tasks.loop(seconds=30)
    async def poll_loop(self):
        db = await get_db()
        for row in await db.due_polls(time.time()):
            g = self.bot.get_guild(int(row["guild_id"]))
            if g: await self.end_poll(row, g)

    @tasks.loop(minutes=10)
    async def ranking_loop(self):
        """Samonaprawcza petla: znajdzie/albo stworzy przypiety ranking i go odswiezy."""
        db = await get_db()
        for g in self.bot.guilds:
            try:
                ch = find_channel(g, CONFIG["channels"]["rewards"])
                if not ch: continue
                top = await db.top_points(10)
                for key, emb in (("rewards_info", build_rewards_info_embed()),
                                 ("ranking", build_ranking_embed(top, g))):
                    rec = await db.get_bot_message(key, str(g.id))
                    msg = None
                    if rec:
                        try: msg = await ch.fetch_message(int(rec["message_id"]))
                        except Exception: msg = None
                    if msg is None:
                        msg = await ch.send(embed=emb)
                    await db.set_bot_message(key, str(g.id), str(ch.id), str(msg.id))
                    try: await msg.edit(embed=emb)
                    except Exception: pass
            except Exception as e:
                logger.error("Ranking loop: %s", e)

    @flush_loop.before_loop
    async def b1(self): await self.bot.wait_until_ready()
    @contest_loop.before_loop
    async def b2(self): await self.bot.wait_until_ready()
    @poll_loop.before_loop
    async def b3(self): await self.bot.wait_until_ready()
    @ranking_loop.before_loop
    async def b4(self): await self.bot.wait_until_ready()

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        role = discord.utils.get(after.guild.roles, name="✅ Zweryfikowany")
        if role and role not in before.roles and role in after.roles:
            db = await get_db()
            if await db.try_one_time(str(after.id), "verification"):
                await self.add_points(str(after.id), CONFIG["activity_points"]["verification"], "Weryfikacja", str(after.guild.id))

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        if not payload.guild_id or (payload.member and payload.member.bot): return
        ch = self.bot.get_channel(payload.channel_id)
        if not ch or norm(ch.name) != norm(CONFIG["channels"]["announcements"]): return
        db = await get_db()
        if await db.try_reaction(str(payload.message_id), str(payload.user_id)):
            await self.add_points(str(payload.user_id), CONFIG["activity_points"]["announcement_reaction"], "Reakcja na ogłoszenie", str(payload.guild_id))

    async def poll_vote(self, interaction, poll_id, vote):
        db = await get_db()
        row = await db.get_poll(poll_id)
        if row and _get(row, "ended_at"):
            return await interaction.response.send_message("❌ Ankieta zakończona.", ephemeral=True)
        if not await db.poll_vote(poll_id, str(interaction.user.id), vote):
            return await interaction.response.send_message("❌ Już głosowałeś w tej ankiecie!", ephemeral=True)
        await self.add_points(str(interaction.user.id), CONFIG["activity_points"]["poll_participation"], f"Ankieta ({vote})", str(interaction.guild_id))
        row = await db.get_poll(poll_id); y, n = await db.poll_counts(poll_id)
        await interaction.message.edit(embed=build_poll_embed(row, y, n, interaction.guild))
        await interaction.response.send_message(f"✅ Głos zapisany: **{'TAK' if vote == 'yes' else 'NIE'}** (+{CONFIG['activity_points']['poll_participation']} pkt)", ephemeral=True)

    async def contest_join(self, interaction, cid):
        db = await get_db()
        c = await db.get_contest(cid)
        if not c or c["finished"]:
            return await interaction.response.send_message("❌ Konkurs zakończony.", ephemeral=True)
        if not await db.contest_join(cid, str(interaction.user.id)):
            return await interaction.response.send_message("❌ Już bierzesz udział!", ephemeral=True)
        await self.add_points(str(interaction.user.id), CONFIG["activity_points"]["contest_participation"], f"Konkurs {cid}", str(interaction.guild_id))
        cnt = await db.contest_count(cid)
        await interaction.message.edit(embed=build_contest_embed(c, cnt, [], interaction.guild))
        await interaction.response.send_message("✅ Bierzesz udział! (+pkt)", ephemeral=True)

    async def end_poll(self, row, guild):
        db = await get_db()
        await db.end_poll(_get(row, "id"), time.time())
        y, n = await db.poll_counts(_get(row, "id"))
        row2 = await db.get_poll(_get(row, "id"))
        ch = guild.get_channel(int(row2["channel_id"])) if guild else None
        if ch:
            try:
                msg = await ch.fetch_message(int(row2["message_id"]))
                await msg.edit(embed=build_poll_embed(row2, y, n, guild), view=None)
            except Exception as e:
                logger.error("Poll end edit: %s", e)
        logger.info("Ankieta %s zakończona", _get(row, "id"))

    async def _finish_contest(self, c):
        db = await get_db()
        parts = await db.contest_participants(c["id"])
        guild = self.bot.get_guild(int(c["guild_id"]))
        ch = guild.get_channel(int(c["channel_id"])) if guild else None
        winners = random.sample(parts, min(c["winners_count"], len(parts))) if parts else []
        await db.finish_contest(c["id"], time.time())
        c2 = await db.get_contest(c["id"])
        e = build_contest_embed(c2, len(parts), winners, guild)
        if ch:
            try:
                msg = await ch.fetch_message(int(c2["message_id"]))
                await msg.edit(embed=e, view=None)
            except Exception:
                await ch.send(embed=e)
            await ch.send(f"🎉 Losowanie zakończone! ({len(parts)} uczestników)")
        logger.info("Konkurs %s zakończony", c["id"])

    # ── komendy ──
    @app_commands.command(name="punkty", description="Sprawdz swoje punkty")
    async def punkty(self, interaction: discord.Interaction):
        db = await get_db(); pts = await db.get_points(str(interaction.user.id))
        await interaction.response.send_message(embed=discord.Embed(title="🎁 Twoje punkty",
            description=f"{interaction.user.mention}: **{pts} punktów**", color=0xF1C40F), ephemeral=True)

    @app_commands.command(name="ranking", description="TOP 10 aktywnych")
    async def ranking(self, interaction: discord.Interaction):
        db = await get_db()
        await interaction.response.send_message(embed=build_ranking_embed(await db.top_points(10), interaction.guild))

    @app_commands.command(name="nagrody-info", description="Regulamin punktow")
    async def nagrody_info(self, interaction: discord.Interaction):
        await interaction.response.send_message(embed=build_rewards_info_embed())

    @app_commands.command(name="punkty-dodaj", description="Dodaj punkty (admin)")
    @app_commands.checks.has_permissions(administrator=True)
    async def punkty_dodaj(self, interaction: discord.Interaction, user: discord.Member, punkty: int, powod: str):
        await self.add_points(str(user.id), punkty, powod, str(interaction.guild_id))
        await interaction.response.send_message(f"✅ {user.mention} +{punkty} pkt ({powod})")

    @app_commands.command(name="punkty-ustaw", description="Ustaw punkty (admin)")
    @app_commands.checks.has_permissions(administrator=True)
    async def punkty_ustaw(self, interaction: discord.Interaction, user: discord.Member, punkty: int):
        db = await get_db(); await db.set_points(str(user.id), punkty)
        await interaction.response.send_message(f"✅ {user.mention} = {punkty} pkt")

    @app_commands.command(name="ankieta", description="Ankieta TAK/NIE w stylu EasyAge")
    @app_commands.checks.has_permissions(administrator=True)
    async def ankieta(self, interaction: discord.Interaction, pytanie: str,
                      opis_tak: str = "", opis_nie: str = "", czas_minuty: int = 0):
        db = await get_db()
        pid = f"ANK-{int(time.time())}"
        end_at = time.time() + czas_minuty * 60 if czas_minuty > 0 else None
        row = {"id": pid, "question": pytanie, "opt_yes": opis_tak or None, "opt_no": opis_nie or None,
               "creator": str(interaction.user.id), "end_at": end_at, "ended_at": None}
        e = build_poll_embed(row, 0, 0, interaction.guild)
        v = discord.ui.View(timeout=None)
        v.add_item(PollButton(pid, "yes", "TAK", discord.ButtonStyle.success))
        v.add_item(PollButton(pid, "no", "NIE", discord.ButtonStyle.danger))
        await interaction.response.send_message("✅ Tworzę ankietę...", ephemeral=True)
        msg = await interaction.channel.send(embed=e, view=v)
        await db.create_poll(pid, str(interaction.guild_id), str(interaction.channel_id), str(msg.id),
                             pytanie, opis_tak or None, opis_nie or None, str(interaction.user.id), end_at)
        self.bot.add_view(v)

    @app_commands.command(name="ankieta-zakoncz", description="Zakoncz ankiete i oglos wyniki")
    @app_commands.checks.has_permissions(administrator=True)
    async def ankieta_zakoncz(self, interaction: discord.Interaction, id_ankiety: str):
        db = await get_db(); row = await db.get_poll(id_ankiety)
        if not row: return await interaction.response.send_message("❌ Nie znaleziono ankiety.", ephemeral=True)
        if _get(row, "ended_at"): return await interaction.response.send_message("ℹ️ Już zakończona.", ephemeral=True)
        await self.end_poll(row, interaction.guild)
        await interaction.response.send_message(f"✅ Ankieta **{id_ankiety}** zakończona.", ephemeral=True)

    @app_commands.command(name="konkurs", description="Konkurs z losowaniem (+pkt)")
    @app_commands.checks.has_permissions(administrator=True)
    async def konkurs(self, interaction: discord.Interaction, opis: str, czas_minuty: int,
                      ile_osob_wygrywa: int, nagroda: str = "Nagroda"):
        db = await get_db()
        cid = f"KONK-{int(time.time())}"
        end = time.time() + czas_minuty * 60
        row = {"id": cid, "description": opis, "winners_count": ile_osob_wygrywa, "end_at": end,
               "finished": 0, "creator": str(interaction.user.id), "prize": nagroda, "ended_at": None}
        e = build_contest_embed(row, 0, [], interaction.guild)
        v = discord.ui.View(timeout=None); v.add_item(ContestButton(cid))
        await interaction.response.send_message("✅ Tworzę konkurs...", ephemeral=True)
        msg = await interaction.channel.send(embed=e, view=v)
        await db.create_contest(cid, str(interaction.guild_id), str(interaction.channel_id), str(msg.id),
                                opis, ile_osob_wygrywa, end, str(interaction.user.id), nagroda)
        self.bot.add_view(v)

async def setup(bot):
    await bot.add_cog(ActivityPointsCog(bot))
