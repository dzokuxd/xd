"""Budowanie embedów."""
import discord
from datetime import datetime
from config import CONFIG

MIESIACE = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
            "lipca", "sierpnia", "września", "października", "listopada", "grudnia"]

def polish_date(dt=None):
    dt = dt or datetime.now()
    return f"{dt.day} {MIESIACE[dt.month - 1]} {dt.year} {dt.strftime('%H:%M')}"

def proposal_bar(percent):
    filled = int(min(percent, 100) / 5)
    return "▓" * filled + "░" * (20 - filled)

def build_proposal_embed(p, guild):
    total = p["votes_for"] + p["votes_against"]
    percent = (p["votes_for"] / total * 100) if total else 0
    author = guild.get_member(int(p["author_id"]))
    mention = author.mention if author else f"<@{p['author_id']}>"
    cfg = {
        "nowa": (0xE67E22, "Nowa propozycja", "🔵 Nowa"),
        "w_dyskusji": (0xF1C40F, "Propozycja w dyskusji", "🟡 W dyskusji"),
        "zaakceptowana": (0x2ECC71, "Zaakceptowana propozycja", "🟢 Zaakceptowana"),
        "dodana": (0x2ECC71, "Zaakceptowana propozycja", "🟢 Zaakceptowana"),
        "odrzucona": (0xE74C3C, "Odrzucona propozycja", "🔴 Odrzucona"),
    }.get(p["status"], (0xE67E22, "Nowa propozycja", "🔵 Nowa"))
    e = discord.Embed(title=cfg[1], description=p["content"], color=cfg[0])
    e.set_thumbnail(url=f"https://mc-heads.net/avatar/{author.name if author else 'MHF_Steve'}/100")
    e.add_field(name="Autor", value=mention, inline=False)
    e.add_field(name="Serwer", value="EasyAge.pl", inline=False)
    e.add_field(name="Status", value=cfg[2], inline=True)
    e.add_field(name="ID", value=f"`{p['id']}`", inline=True)
    th = CONFIG["proposals"]
    e.add_field(name="Głosy", value=(
        f"**Za {p['votes_for']}** | **Przeciw {p['votes_against']}** | **Razem {total}**\n"
        f"**Poparcie: {int(percent)}%** | **Prog: {th['threshold_votes']} głosów i {th['threshold_percent']}% za**"), inline=False)
    e.add_field(name="\u200b", value=f"`{proposal_bar(percent)}`", inline=False)
    if p.get("thread_id"):
        t = guild.get_thread(int(p["thread_id"]))
        e.add_field(name="Dyskusja", value=t.mention if t else "#nieznane", inline=False)
    if p["status"] in ("zaakceptowana", "dodana") and p.get("accepted_by"):
        m = guild.get_member(int(p["accepted_by"]))
        e.add_field(name="Zaakceptował", value=m.mention if m else f"<@{p['accepted_by']}>", inline=False)
    if p["status"] == "odrzucona" and p.get("rejected_by"):
        m = guild.get_member(int(p["rejected_by"]))
        e.add_field(name="Odrzucił", value=m.mention if m else f"<@{p['rejected_by']}>", inline=False)
    return e

def build_rewards_info_embed():
    c = CONFIG["activity_points"]
    e = discord.Embed(
        title="System punktów aktywności discord",
        description=("Chcemy nagradzać najbardziej zaangażowanych członków naszej społeczności na Discordzie! 🎉\n"
                     "Dzięki naszemu systemowi punktów aktywności, możesz zdobywać punkty za różne działania na serwerze, "
                     "a w przyszłości wymieniać je na wyjątkowe przedmioty, kody rabatowe i inne niespodzianki na naszym serwerze Minecraft! 🎮🏆\n\n"
                     "Oto lista aktywności, za które możesz zdobywać punkty:"),
        color=0x3498DB)
    e.add_field(name="🌟 Nagrody za Aktywność:", value=(
        f"1. Zweryfikowanie się na serwerze: `+{c['verification']} punktów`\n"
        f"2. Spędzanie czasu na Discordzie: `+{c['daily_online']} punktów/dzień`\n"
        f"3. Spędzanie czasu na Discordzie (booster): `+{c['daily_online_booster']} punktów/dzień`\n"
        f"4. Dodanie propozycji (po akceptacji): `+{c['proposal_accepted']} punktów`\n"
        f"5. Głosowanie na propozycję innej osoby: `+{c['proposal_vote']} punkt`\n"
        f"6. Dodanie komentarza do propozycji innej osoby: `+{c['proposal_comment']} punkt`\n"
        f"7. Udział w ankiecie: `+{c['poll_participation']} punkty`\n"
        f"8. Udział w konkursie/losowaniu: `+{c['contest_participation']} punkty`\n"
        f"9. Zareagowanie na ogłoszenia: `+{c['announcement_reaction']} punkty`"), inline=False)
    e.set_footer(text="EasyAge.pl • System nagród")
    return e

def build_ranking_embed(top, guild):
    e = discord.Embed(
        title="TOP - 10 Najbardziej aktywnych",
        description=("Oto lista graczy, którzy zebrali najwięcej punktów za swoją aktywność na naszym serwerze Discord. 👑\n"
                     "Gratulacje dla wszystkich, którzy znaleźli się w czołówce!"),
        color=0x3498DB)
    lines = []
    for i, t in enumerate(top, 1):
        m = guild.get_member(int(t["user_id"]))
        name = m.mention if m else f"<@{t['user_id']}>"
        lines.append(f"{i}. {name} - `{t['total']} punktów`")
    e.add_field(name="\u200b", value="\n".join(lines) if lines else "Brak danych", inline=False)
    e.add_field(name="\u200b", value=(
        f"Data aktualizacji: `{polish_date()}`\n\n"
        "🎉 Wielkie brawa dla liderów rankingu!\n"
        "Pamiętajcie, że każdy punkt przybliża Was do zdobycia niesamowitych nagród i specjalnych przywilejów na naszym serwerze! 🚀\n\n"
        "**Chcesz znaleźć się na tej liście?**\n"
        "Bądź aktywny, bierz udział w wydarzeniach i angażuj się w życie naszej społeczności, a może to właśnie Ty zdominujesz ranking! 💯\n\n"
        "Pozdrawiamy, Zespół EasyAge.pl 🚀"), inline=False)
    return e
