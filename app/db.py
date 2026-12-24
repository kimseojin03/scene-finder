"""SQLite 데이터베이스. 테이블 구조는 기획서 7장을 따른다."""
import json
import re
import sqlite3
import threading
from pathlib import Path

ROOT = Path(__file__).parent
lock = threading.RLock()
con = sqlite3.connect(ROOT / "scenefinder.db", check_same_thread=False)
con.row_factory = sqlite3.Row
con.execute("PRAGMA foreign_keys=ON")
con.executescript("""
CREATE TABLE IF NOT EXISTS movies(
  id TEXT PRIMARY KEY, title TEXT, original TEXT, year INTEGER, genre TEXT, about TEXT,
  url TEXT, poster TEXT, duration REAL, license TEXT, licenseKind TEXT, credit TEXT, excerpt TEXT,
  status TEXT, stage TEXT, progress INTEGER DEFAULT 0, error TEXT, public INTEGER DEFAULT 0,
  "by" TEXT, createdAt INTEGER);
CREATE TABLE IF NOT EXISTS scenes(
  id TEXT PRIMARY KEY, movieId TEXT REFERENCES movies(id) ON DELETE CASCADE, n INTEGER,
  "start" REAL, "end" REAL, title TEXT, context TEXT, "desc" TEXT, emotion TEXT, situation TEXT,
  spoiler INTEGER DEFAULT 0, reveal REAL, thumb TEXT, public INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS keywords(
  id INTEGER PRIMARY KEY, name TEXT, normalized TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS scene_keywords(
  scene_id TEXT REFERENCES scenes(id) ON DELETE CASCADE, keyword_id INTEGER REFERENCES keywords(id),
  type TEXT, importance INTEGER, reason TEXT, position INTEGER, PRIMARY KEY(scene_id, keyword_id));
CREATE TABLE IF NOT EXISTS keyword_aliases(
  keyword_id INTEGER REFERENCES keywords(id) ON DELETE CASCADE, name TEXT, normalized TEXT,
  PRIMARY KEY(keyword_id, normalized));
CREATE TABLE IF NOT EXISTS subtitles(
  id INTEGER PRIMARY KEY, movie_id TEXT REFERENCES movies(id) ON DELETE CASCADE, s REAL, e REAL, t TEXT);
CREATE TABLE IF NOT EXISTS recall_words(
  id TEXT PRIMARY KEY, scene_id TEXT REFERENCES scenes(id) ON DELETE CASCADE, word TEXT, at INTEGER);
CREATE TABLE IF NOT EXISTS my_records(id TEXT PRIMARY KEY, data TEXT);
""")
if "source" not in [r[1] for r in con.execute("PRAGMA table_info(movies)")]:  # 예전 데이터베이스에 원본 링크 칸 추가
    with con:
        con.execute("ALTER TABLE movies ADD COLUMN source TEXT")
        con.execute("UPDATE movies SET source=url WHERE url LIKE 'https://%'")
MOVIE = [r[1] for r in con.execute("PRAGMA table_info(movies)")]
SCENE = [r[1] for r in con.execute("PRAGMA table_info(scenes)")]


def norm(word):
    return re.sub(r"[\"“”'‘’\s?!.,]", "", str(word)).lower()


def upsert(table, cols, row):
    keys = [k for k in cols if k in row]
    names = ",".join(f'"{k}"' for k in keys)
    sets = ",".join(f'"{k}"=excluded."{k}"' for k in keys if k != "id")
    con.execute(f'INSERT INTO {table}({names}) VALUES({",".join("?" * len(keys))}) '
                f'ON CONFLICT(id) DO UPDATE SET {sets}', [row[k] for k in keys])


def change(table, cols, id_, row):
    keys = [k for k in cols if k in row and k != "id"]
    if keys:
        con.execute(f'UPDATE {table} SET {",".join(f"{chr(34)}{k}{chr(34)}=?" for k in keys)} WHERE id=?',
                    [row[k] for k in keys] + [id_])


def set_keywords(scene_id, words):
    con.execute("DELETE FROM scene_keywords WHERE scene_id=?", (scene_id,))
    for i, k in enumerate(words):
        name = str(k.get("w", "")).strip()[:24]
        if not norm(name):
            continue
        con.execute("INSERT OR IGNORE INTO keywords(name,normalized) VALUES(?,?)", (name, norm(name)))
        kid = con.execute("SELECT id FROM keywords WHERE normalized=?", (norm(name),)).fetchone()[0]
        con.execute("INSERT OR IGNORE INTO scene_keywords VALUES(?,?,?,?,?,?)",
                    (scene_id, kid, k.get("type", ""), max(1, min(5, int(k.get("imp") or 3))), k.get("why", ""), i))
        if k.get("alt"):
            set_aliases(kid, name, k["alt"])


def set_aliases(keyword_id, name, words):
    """키워드의 비슷한 말을 저장한다. 화면에는 안 보이고 검색에만 쓴다."""
    for w in words[:8]:
        w = str(w).strip()[:24]
        if norm(w) and norm(w) != norm(name):
            con.execute("INSERT OR IGNORE INTO keyword_aliases VALUES(?,?,?)", (keyword_id, w, norm(w)))


def public_keywords():
    with lock:
        return [dict(r) for r in con.execute("""SELECT DISTINCT k.id,k.name FROM keywords k JOIN scene_keywords sk ON sk.keyword_id=k.id
            JOIN scenes s ON s.id=sk.scene_id JOIN movies m ON m.id=s.movieId
            WHERE s.public=1 AND m.public=1 AND m.licenseKind<>'none' ORDER BY k.id""")]


def without_aliases():
    with lock:
        return [dict(r) for r in con.execute("""SELECT k.id,k.name,group_concat(DISTINCT m.title) movies,group_concat(DISTINCT sk.reason) reason
            FROM keywords k JOIN scene_keywords sk ON sk.keyword_id=k.id JOIN scenes s ON s.id=sk.scene_id JOIN movies m ON m.id=s.movieId
            WHERE NOT EXISTS(SELECT 1 FROM keyword_aliases a WHERE a.keyword_id=k.id AND a.normalized<>k.normalized) GROUP BY k.id""")]


def set_subtitles(movie_id, cues):
    con.execute("DELETE FROM subtitles WHERE movie_id=?", (movie_id,))
    con.executemany("INSERT INTO subtitles(movie_id,s,e,t) VALUES(?,?,?,?)",
                    [(movie_id, c["s"], c["e"], c["t"]) for c in cues])


def save_scene(row):
    upsert("scenes", SCENE, row)
    set_keywords(row["id"], row.get("keywords", []))


def update_movie(id_, **row):
    with lock, con:
        change("movies", MOVIE, id_, row)


def state():
    """화면에 필요한 모든 기록을 한 번에 읽는다."""
    with lock:
        movies = [dict(r) for r in con.execute("SELECT * FROM movies")]
        scenes = [dict(r) for r in con.execute("SELECT * FROM scenes")]
        subs, words, alts = {}, {}, {}
        for r in con.execute("SELECT a.* FROM keyword_aliases a JOIN keywords k ON k.id=a.keyword_id WHERE a.normalized<>k.normalized"):
            alts.setdefault(r["keyword_id"], []).append(r["name"])
        for r in con.execute("SELECT * FROM subtitles ORDER BY s"):
            subs.setdefault(r["movie_id"], []).append({"s": r["s"], "e": r["e"], "t": r["t"]})
        for r in con.execute("SELECT sk.*,k.name FROM scene_keywords sk JOIN keywords k ON k.id=sk.keyword_id ORDER BY position"):
            words.setdefault(r["scene_id"], []).append({"w": r["name"], "type": r["type"], "imp": r["importance"], "why": r["reason"], "alt": alts.get(r["keyword_id"], [])})
        recall = [{"id": r["id"], "sceneId": r["scene_id"], "word": r["word"], "at": r["at"]} for r in con.execute("SELECT * FROM recall_words")]
        me = con.execute("SELECT data FROM my_records WHERE id='me'").fetchone()
    for m in movies:
        m["public"] = bool(m["public"])
    for s in scenes:
        a, b = s["start"], s["end"]
        s.update(public=bool(s["public"]), clip="", keywords=words.get(s["id"], []),
                 cues=[{"s": round(max(0, c["s"] - a), 2), "e": round(min(b, c["e"]) - a, 2), "t": c["t"]}
                       for c in subs.get(s["movieId"], []) if c["e"] > a + .3 and c["s"] < b - .3])
    return {"movies": movies, "scenes": scenes, "recall": recall, "me": json.loads(me[0]) if me else None,
            "subtitles": [{"id": m["id"], "cues": subs.get(m["id"], [])} for m in movies]}


def seed():
    with lock, con:
        if con.execute("SELECT 1 FROM movies").fetchone() or con.execute("SELECT 1 FROM my_records WHERE id='seeded'").fetchone():
            return
        load = lambda f: json.loads(f.read_text(encoding="utf-8"))
        for f in sorted((ROOT / "seed").glob("movies__*.json")):
            id_ = f.stem.split("__")[1]
            upsert("movies", MOVIE, {**load(f), "id": id_})
            set_subtitles(id_, load(ROOT / "seed" / f"subtitles__{id_}.json")["cues"])
        for f in (ROOT / "seed").glob("scenes__*.json"):
            save_scene(load(f))
        con.execute("INSERT INTO my_records VALUES('seeded','1')")
