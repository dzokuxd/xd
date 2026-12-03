import re

def norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"-{2,}", "-", s)
    return s.strip("-")

def clean(s: str) -> str:
    s = re.sub(r"[.:|]", "", s)
    s = s.lower()
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-{2,}", "-", s)
    return s.strip("-")

def pretty(name: str, voice: bool = False) -> str:
    """Ikona→tekst. Voice zachowuje spacje/wielkie litery/dwukropki."""
    if " . " in name:
        name = name.replace(" . ", "→")
    else:
        name = re.sub(r"^(\S+)\s+", r"\1→", name, count=1)
    if not voice:
        name = re.sub(r"\s+", "-", name.lower())
        name = re.sub(r"-{2,}", "-", name).strip("-")
    return name

def find_channel(guild, name):
    n = norm(name)
    for c in guild.channels:
        if norm(c.name) == n:
            return c
    return None
