"""Baza SQLite (aiosqlite)."""
import aiosqlite
from typing import Optional, List, Dict, Any
from config import DATABASE_FILE, logger

class Database:
    _instance = None

    @classmethod
    async def get(cls):
        if cls._instance is None:
            cls._instance = cls()
            cls._instance.db = await aiosqlite.connect(DATABASE_FILE)
            cls._instance.db.row_factory = aiosqlite.Row
            await cls._instance._tables()
            logger.info("Baza danych gotowa: %s", DATABASE_FILE)
        return cls._instance

    async def _tables(self):
        await self.db.executescript("""
        CREATE TABLE IF NOT EXISTS proposals(
            id TEXT PRIMARY KEY, author_id TEXT, content TEXT,
            votes_for INTEGER DEFAULT 0, votes_against INTEGER DEFAULT 0,
            status TEXT DEFAULT 'nowa', thread_id TEXT, message_id TEXT, channel_id TEXT,
            accepted_by TEXT, rejected_by TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS votes(
            proposal_id TEXT, user_id TEXT, vote_type TEXT,
            PRIMARY KEY(proposal_id, user_id));
        CREATE TABLE IF NOT EXISTS activity_points(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, guild_id TEXT,
            points INTEGER, reason TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS one_time_awards(user_id TEXT, award_key TEXT, PRIMARY KEY(user_id, award_key));
        CREATE TABLE IF NOT EXISTS polls(
            id TEXT PRIMARY KEY, guild_id TEXT, channel_id TEXT, message_id TEXT, question TEXT);
        CREATE TABLE IF NOT EXISTS poll_votes(poll_id TEXT, user_id TEXT, vote TEXT, PRIMARY KEY(poll_id, user_id));
        CREATE TABLE IF NOT EXISTS contests(
            id TEXT PRIMARY KEY, guild_id TEXT, channel_id TEXT, message_id TEXT,
            description TEXT, winners_count INTEGER, end_at REAL, finished INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS contest_participants(contest_id TEXT, user_id TEXT, PRIMARY KEY(contest_id, user_id));
        CREATE TABLE IF NOT EXISTS announcement_reactions(message_id TEXT, user_id TEXT, PRIMARY KEY(message_id, user_id));
        CREATE TABLE IF NOT EXISTS comment_awards(user_id TEXT, proposal_id TEXT, cnt INTEGER DEFAULT 0, PRIMARY KEY(user_id, proposal_id));
        CREATE TABLE IF NOT EXISTS presence_sessions(user_id TEXT, guild_id TEXT, since REAL, awarded_seconds REAL DEFAULT 0, PRIMARY KEY(user_id, guild_id));
        CREATE TABLE IF NOT EXISTS bot_messages(key TEXT, guild_id TEXT, channel_id TEXT, message_id TEXT, PRIMARY KEY(key, guild_id));
        CREATE INDEX IF NOT EXISTS idx_points_user ON activity_points(user_id);
        CREATE INDEX IF NOT EXISTS idx_prop_status ON proposals(status);
        """)
        for _col, _typ in [("opt_yes","TEXT"),("opt_no","TEXT"),("creator","TEXT"),("end_at","REAL"),("ended_at","REAL")]:
            try: await self.db.execute(f"ALTER TABLE polls ADD COLUMN {_col} {_typ}")
            except Exception: pass
        for _col, _typ in [("creator","TEXT"),("prize","TEXT"),("ended_at","REAL")]:
            try: await self.db.execute(f"ALTER TABLE contests ADD COLUMN {_col} {_typ}")
            except Exception: pass
        await self.db.commit()

    async def _exec(self, sql, params=()):
        cur = await self.db.execute(sql, params)
        await self.db.commit()
        return cur

    async def _one(self, sql, params=()):
        cur = await self.db.execute(sql, params)
        row = await cur.fetchone()
        return dict(row) if row else None

    async def _all(self, sql, params=()):
        cur = await self.db.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]

    # ── Propozycje ──
    async def create_proposal(self, pid, author, content):
        await self._exec("INSERT INTO proposals(id,author_id,content) VALUES(?,?,?)", (pid, author, content))

    async def get_proposal(self, pid):
        return await self._one("SELECT * FROM proposals WHERE id=?", (pid,))

    async def all_proposals(self, status=None):
        if status:
            return await self._all("SELECT * FROM proposals WHERE status=? ORDER BY created_at DESC", (status,))
        return await self._all("SELECT * FROM proposals ORDER BY created_at DESC")

    async def next_proposal_number(self):
        row = await self._one("SELECT COUNT(*) c FROM proposals")
        return row["c"] + 1

    async def set_proposal_status(self, pid, status, admin=None):
        if status in ("zaakceptowana", "dodana"):
            await self._exec("UPDATE proposals SET status=?, accepted_by=? WHERE id=?", (status, admin, pid))
        elif status == "odrzucona":
            await self._exec("UPDATE proposals SET status=?, rejected_by=? WHERE id=?", (status, admin, pid))
        else:
            await self._exec("UPDATE proposals SET status=? WHERE id=?", (status, pid))

    async def set_proposal_thread(self, pid, thread_id, message_id, channel_id):
        await self._exec("UPDATE proposals SET thread_id=?, message_id=?, channel_id=? WHERE id=?",
                         (thread_id, message_id, channel_id, pid))

    async def delete_proposal(self, pid):
        await self._exec("DELETE FROM votes WHERE proposal_id=?", (pid,))
        await self._exec("DELETE FROM proposals WHERE id=?", (pid,))

    async def get_vote(self, pid, uid):
        r = await self._one("SELECT vote_type FROM votes WHERE proposal_id=? AND user_id=?", (pid, uid))
        return r["vote_type"] if r else None

    async def set_vote(self, pid, uid, vtype):
        await self._exec("INSERT OR REPLACE INTO votes VALUES(?,?,?)", (pid, uid, vtype))
        f = await self._one("SELECT COUNT(*) c FROM votes WHERE proposal_id=? AND vote_type='for'", (pid,))
        a = await self._one("SELECT COUNT(*) c FROM votes WHERE proposal_id=? AND vote_type='against'", (pid,))
        await self._exec("UPDATE proposals SET votes_for=?, votes_against=? WHERE id=?", (f["c"], a["c"], pid))

    # ── Punkty ──
    async def add_points(self, uid, guild, pts, reason):
        await self._exec("INSERT INTO activity_points(user_id,guild_id,points,reason) VALUES(?,?,?,?)",
                         (uid, guild, pts, reason))

    async def get_points(self, uid):
        r = await self._one("SELECT COALESCE(SUM(points),0) t FROM activity_points WHERE user_id=?", (uid,))
        return r["t"]

    async def set_points(self, uid, pts):
        await self._exec("DELETE FROM activity_points WHERE user_id=?", (uid,))
        await self._exec("INSERT INTO activity_points(user_id,points,reason) VALUES(?,?,'korekta')", (uid, pts))

    async def top_points(self, limit=10):
        return await self._all("SELECT user_id, SUM(points) total FROM activity_points GROUP BY user_id ORDER BY total DESC LIMIT ?", (limit,))

    async def try_one_time(self, uid, key):
        cur = await self._exec("INSERT OR IGNORE INTO one_time_awards VALUES(?,?)", (uid, key))
        return cur.rowcount > 0

    # ── Ankiety / konkursy ──
    async def create_poll(self, pid, guild, channel, message, question, opt_yes=None, opt_no=None, creator=None, end_at=None):
        await self._exec("INSERT INTO polls(id,guild_id,channel_id,message_id,question,opt_yes,opt_no,creator,end_at) VALUES(?,?,?,?,?,?,?,?,?)",
                         (pid, guild, channel, message, question, opt_yes, opt_no, creator, end_at))

    async def get_poll(self, pid):
        return await self._one("SELECT * FROM polls WHERE id=?", (pid,))

    async def all_polls(self):
        return await self._all("SELECT * FROM polls")

    async def poll_vote(self, pid, uid, vote):
        cur = await self._exec("INSERT OR IGNORE INTO poll_votes VALUES(?,?,?)", (pid, uid, vote))
        return cur.rowcount > 0

    async def poll_counts(self, pid):
        y = await self._one("SELECT COUNT(*) c FROM poll_votes WHERE poll_id=? AND vote='yes'", (pid,))
        n = await self._one("SELECT COUNT(*) c FROM poll_votes WHERE poll_id=? AND vote='no'", (pid,))
        return y["c"], n["c"]

    async def end_poll(self, pid, ended_at):
        await self._exec("UPDATE polls SET ended_at=? WHERE id=?", (ended_at, pid))

    async def due_polls(self, now):
        return await self._all("SELECT * FROM polls WHERE ended_at IS NULL AND end_at IS NOT NULL AND end_at<=?", (now,))

    async def create_contest(self, cid, guild, channel, message, desc, winners, end_at, creator=None, prize=None):
        await self._exec("INSERT INTO contests(id,guild_id,channel_id,message_id,description,winners_count,end_at,finished,creator,prize) VALUES(?,?,?,?,?,?,?,?,?,0)",
                         (cid, guild, channel, message, desc, winners, end_at, creator, prize))

    async def get_contest(self, cid):
        return await self._one("SELECT * FROM contests WHERE id=?", (cid,))

    async def due_contests(self, now):
        return await self._all("SELECT * FROM contests WHERE finished=0 AND end_at<=?", (now,))

    async def all_active_contests(self):
        return await self._all("SELECT * FROM contests WHERE finished=0")

    async def contest_join(self, cid, uid):
        cur = await self._exec("INSERT OR IGNORE INTO contest_participants VALUES(?,?)", (cid, uid))
        return cur.rowcount > 0

    async def contest_participants(self, cid):
        return [r["user_id"] for r in await self._all("SELECT user_id FROM contest_participants WHERE contest_id=?", (cid,))]

    async def contest_count(self, cid):
        r = await self._one("SELECT COUNT(*) c FROM contest_participants WHERE contest_id=?", (cid,))
        return r["c"]

    async def finish_contest(self, cid, ended_at=None):
        await self._exec("UPDATE contests SET finished=1, ended_at=? WHERE id=?", (ended_at, cid))

    # ── Reakcje / komentarze ──
    async def try_reaction(self, mid, uid):
        cur = await self._exec("INSERT OR IGNORE INTO announcement_reactions VALUES(?,?)", (mid, uid))
        return cur.rowcount > 0

    async def comment_count(self, uid, pid):
        r = await self._one("SELECT cnt FROM comment_awards WHERE user_id=? AND proposal_id=?", (uid, pid))
        return r["cnt"] if r else 0

    async def inc_comment(self, uid, pid):
        await self._exec("INSERT INTO comment_awards VALUES(?,?,1) ON CONFLICT(user_id,proposal_id) DO UPDATE SET cnt=cnt+1", (uid, pid))

    # ── Presence ──
    async def start_session(self, uid, guild, now):
        await self._exec("INSERT OR REPLACE INTO presence_sessions(user_id,guild_id,since,awarded_seconds) VALUES(?,?,?,0)", (uid, guild, now))

    async def get_session(self, uid, guild):
        return await self._one("SELECT * FROM presence_sessions WHERE user_id=? AND guild_id=?", (uid, guild))

    async def all_sessions(self):
        return await self._all("SELECT * FROM presence_sessions")

    async def update_awarded(self, uid, guild, seconds):
        await self._exec("UPDATE presence_sessions SET awarded_seconds=? WHERE user_id=? AND guild_id=?", (seconds, uid, guild))

    async def end_session(self, uid, guild):
        await self._exec("DELETE FROM presence_sessions WHERE user_id=? AND guild_id=?", (uid, guild))

    # ── Wiadomości bota ──
    async def set_bot_message(self, key, guild, channel, message):
        await self._exec("INSERT OR REPLACE INTO bot_messages VALUES(?,?,?,?)", (key, guild, channel, message))

    async def get_bot_message(self, key, guild):
        return await self._one("SELECT * FROM bot_messages WHERE key=? AND guild_id=?", (key, guild))

async def get_db():
    return await Database.get()
