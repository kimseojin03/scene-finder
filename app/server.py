"""SCENE FINDER 서버. 이 컴퓨터에서만 접속된다."""
import asyncio
import mimetypes
import re
import subprocess
import threading
import time
import uuid
import webbrowser

import imageio_ffmpeg
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

import ai
import db

ROOT = db.ROOT
PORT = 8000
NAMES = {"none": "권리 미확인", "pd": "퍼블릭 도메인", "cc": "CC 라이선스", "ok": "이용 허락"}
app = FastAPI()
mimetypes.add_type("video/mp4", ".mp4")  # 윈도우 설정에 따라 영상으로 인식되지 않는 것을 막는다
mimetypes.add_type("video/webm", ".webm")
mimetypes.add_type("text/javascript", ".js")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
db.seed()
with db.lock, db.con:  # 분석 도중 꺼졌던 영화 정리
    db.con.execute("UPDATE movies SET status=CASE WHEN EXISTS(SELECT 1 FROM scenes WHERE movieId=movies.id) THEN 'done' ELSE 'stopped' END WHERE status='analyzing'")


@app.exception_handler(ai.UserError)
def user_error(_, e):
    return JSONResponse({"detail": str(e)}, 400)


def probe(src):
    """영상 정보와 길이(초)를 읽는다."""
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    info = subprocess.run([exe, "-hide_banner", "-i", str(src)], capture_output=True).stderr.decode("utf-8", "ignore")
    t = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    if not t or "Video:" not in info:
        raise ai.UserError("영상 파일을 읽지 못했어요.")
    return info, int(t[1]) * 3600 + int(t[2]) * 60 + float(t[3])


def convert(src, dst, force=False):
    """MKV를 브라우저가 열 수 있는 MP4로 바꾸고 길이를 돌려준다."""
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    info, duration = probe(src)
    video = ["-c:v", "copy"] if not force and "Video: h264" in info and "yuv420p(" in info else ["-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    done = subprocess.run([exe, "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?", *video,
                           "-c:a", "aac", "-ac", "2", "-movflags", "+faststart", str(dst)])
    if done.returncode:
        raise ai.UserError("MP4로 바꾸지 못했어요. 다른 파일로 해보세요.")
    return duration


async def receive(request, id_, ext):
    """보낸 영상을 films 폴더에 저장한다. MKV는 MP4로 바꾼다."""
    if ext not in ("mp4", "webm", "mkv"):
        raise HTTPException(400, "MP4, WebM, MKV 파일만 올릴 수 있어요.")
    path = ROOT / "films" / f"{id_}.{ext}"
    try:
        with path.open("wb") as f:
            async for chunk in request.stream():
                f.write(chunk)
        if ext != "mkv":
            return path, (await asyncio.to_thread(probe, path))[1]
        src, path = path, path.with_suffix(".mp4")
        try:
            return path, await asyncio.to_thread(convert, src, path)
        finally:
            src.unlink(missing_ok=True)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def movie(id_):
    row = db.con.execute("SELECT * FROM movies WHERE id=?", (id_,)).fetchone()
    if not row:
        raise HTTPException(404, "영화를 찾을 수 없어요.")
    return dict(row)


@app.get("/api/state")
def get_state():
    return {**db.state(), "key": bool(ai.setting("GEMINI_API_KEY")),
            "similar": {**ai.similar_state, "missing": len(db.without_aliases())}}


@app.post("/api/movies")
async def add_movie(request: Request, title: str, duration: float, ext: str, year: int | None = None, genre: str = "", kind: str = "none", credit: str = ""):
    if kind not in NAMES:
        raise HTTPException(400, "이용 권리를 골라주세요.")
    id_ = "m" + uuid.uuid4().hex[:8]
    path, duration = await receive(request, id_, ext)
    with db.lock, db.con:
        db.upsert("movies", db.MOVIE, dict(id=id_, title=title[:80], year=year, genre=genre[:40], about="", url=f"films/{path.name}", poster="",
                  duration=duration, license=NAMES[kind], licenseKind=kind, credit=credit[:200], status="registered", public=0, createdAt=int(time.time() * 1000)))
    return {"id": id_}


def draw_thumbs(id_, path, poster=True):
    """저장된 장면 시간에 맞춰 실제 장면 사진을 만든다."""
    with db.lock:
        rows = [dict(r) for r in db.con.execute('SELECT id,"start","end" FROM scenes WHERE movieId=? ORDER BY n', (id_,))]
    for i, r in enumerate(rows):
        thumb = ai.thumbnail(path, r["start"], r["end"], r["id"])
        with db.lock, db.con:
            db.change("scenes", db.SCENE, r["id"], {"thumb": thumb})
            if i == 0 and poster:
                db.change("movies", db.MOVIE, id_, {"poster": thumb})


@app.post("/api/movies/{id_}/file")
async def attach(request: Request, id_: str, ext: str):
    """유튜브 링크로 등록한 영화에 파일을 연결한다. 분석 결과는 그대로 둔다."""
    m = movie(id_)
    if id_ in ai.stops:
        raise HTTPException(400, "분석이 끝난 뒤에 연결해주세요.")
    path, duration = await receive(request, id_, ext)
    if abs(duration - m["duration"]) > 5:
        path.unlink(missing_ok=True)
        raise HTTPException(400, f"유튜브 영상과 길이가 달라요. ({duration:.0f}초, 유튜브 {m['duration']:.0f}초) 같은 영화의 전체 파일인지 확인해주세요.")
    await asyncio.to_thread(draw_thumbs, id_, path)
    db.update_movie(id_, url=f"films/{path.name}")
    return {"ok": True}


@app.post("/api/movies/{id_}/repair")
def repair(id_: str):
    """브라우저가 못 여는 영상을 다시 변환한다."""
    m = movie(id_)
    old = ROOT / m["url"]
    if id_ in ai.stops or not m["url"].startswith("films/") or not old.exists():
        raise HTTPException(400, "지금은 바꿀 수 없어요. 분석 중이거나 영화 파일이 없어요.")
    new = ROOT / "films" / f"{id_}-{uuid.uuid4().hex[:4]}.mp4"
    try:
        convert(old, new, force=True)
    except BaseException:
        new.unlink(missing_ok=True)
        raise
    db.update_movie(id_, url=f"films/{new.name}")
    try:
        old.unlink()
    except OSError:
        pass  # 재생 중이면 윈도우가 지우지 못하게 막는다
    return {"ok": True}


@app.post("/api/youtube")
def add_youtube(row: dict):
    vid, kind = str(row.get("vid", "")), row.get("kind", "none")
    if not re.fullmatch(r"[\w-]{11}", vid) or kind not in NAMES or not float(row.get("duration") or 0) > 0:
        raise HTTPException(400, "유튜브 주소를 확인해주세요.")
    id_ = "m" + uuid.uuid4().hex[:8]
    with db.lock, db.con:
        db.upsert("movies", db.MOVIE, dict(id=id_, title=str(row.get("title") or "제목 없음")[:80], year=row.get("year"), genre=str(row.get("genre", ""))[:40], about="",
                  url=f"https://www.youtube.com/watch?v={vid}", source=f"https://www.youtube.com/watch?v={vid}", poster=f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", duration=float(row["duration"]),
                  license=NAMES[kind], licenseKind=kind, credit=str(row.get("credit", ""))[:200], status="registered", public=0, createdAt=int(time.time() * 1000)))
    return {"id": id_}


@app.post("/api/movies/{id_}/analyze")
def analyze(id_: str):
    ai.start(movie(id_))
    return {"ok": True}


@app.post("/api/movies/{id_}/stop")
def stop(id_: str):
    if id_ in ai.stops:
        ai.stops[id_].set()
        db.update_movie(id_, stage="중단하는 중")
    return {"ok": True}


@app.post("/api/search")
def search(body: dict):
    try:
        return {"keywords": ai.find_keywords(str(body.get("q", "")))}
    except Exception as e:
        print("검색 오류:", type(e).__name__, e)
        raise HTTPException(502, ai.explain(e))


@app.post("/api/similar")
def similar():
    ai.client()
    threading.Thread(target=ai.fill_similar, daemon=True).start()
    return {"ok": True}


@app.middleware("http")
async def fresh(request: Request, call_next):
    """업데이트한 화면이 바로 보이도록 브라우저가 매번 새 파일인지 확인하게 한다."""
    r = await call_next(request)
    if not request.url.path.startswith(("/films", "/thumbs")):
        r.headers["Cache-Control"] = "no-cache"
    return r


@app.post("/api/ai")
def ask(body: dict):
    try:
        return {"text": ai.ask(body["turns"], bool(body.get("json")))}
    except Exception as e:
        print("AI 오류:", type(e).__name__, e)
        raise HTTPException(502, ai.explain(e))


@app.put("/api/doc/{table}/{id_}")
def write(table: str, id_: str, row: dict):
    with db.lock, db.con:
        if table == "movies":
            if row.get("public") and (row.get("licenseKind") or movie(id_)["licenseKind"]) == "none":
                raise HTTPException(400, "이용 권리를 확인한 영화만 공개할 수 있어요.")
            db.change("movies", db.MOVIE, id_, row)
        elif table == "scenes":
            db.change("scenes", db.SCENE, id_, row)
            if "start" in row:  # 시작 시간을 바꾸면 썸네일도 새 첫 화면으로
                s = db.con.execute('SELECT s."start",s."end",m.url FROM scenes s JOIN movies m ON m.id=s.movieId WHERE s.id=?', (id_,)).fetchone()
                if s and s["url"].startswith("films/"):
                    db.change("scenes", db.SCENE, id_, {"thumb": ai.thumbnail(ROOT / s["url"], s["start"], s["end"], id_)})
            if "keywords" in row:
                db.set_keywords(id_, row["keywords"])
                threading.Timer(1, ai.fill_similar).start()
        elif table == "recall":
            db.con.execute("INSERT INTO recall_words VALUES(?,?,?,?)", (id_, row["sceneId"], str(row["word"])[:20], row["at"]))
        elif table == "me":
            db.con.execute("INSERT OR REPLACE INTO my_records VALUES('me',?)", (db.json.dumps(row),))
        else:
            raise HTTPException(404)
    return {"ok": True}


@app.delete("/api/movies/{id_}")
def remove(id_: str):
    if id_ in ai.stops:
        raise HTTPException(400, "분석을 먼저 중단해주세요.")
    m = movie(id_)
    with db.lock, db.con:
        thumbs = [r[0] for r in db.con.execute("SELECT thumb FROM scenes WHERE movieId=?", (id_,))]
        db.con.execute("DELETE FROM movies WHERE id=?", (id_,))
    for f in [m["url"], *thumbs]:
        if f and not f.startswith("https://"):
            (ROOT / f.split("?")[0]).unlink(missing_ok=True)
    return {"ok": True}


def refresh_thumbs():
    """예전 방식의 썸네일을 한 번만 장면의 첫 화면으로 바꾼다."""
    with db.lock:
        if db.con.execute("SELECT 1 FROM my_records WHERE id='first_frame'").fetchone():
            return
        rows = [dict(r) for r in db.con.execute("SELECT id,url FROM movies WHERE url LIKE 'films/%'")]
    for m in rows:
        try:
            draw_thumbs(m["id"], ROOT / m["url"], poster=False)
        except Exception as e:
            print("썸네일을 만들지 못했어요:", m["id"], e)
    with db.lock, db.con:
        db.con.execute("INSERT OR REPLACE INTO my_records VALUES('first_frame','1')")


threading.Thread(target=refresh_thumbs, daemon=True).start()
threading.Thread(target=ai.fill_similar, daemon=True).start()
app.mount("/films", StaticFiles(directory=ROOT / "films"))
app.mount("/thumbs", StaticFiles(directory=ROOT / "thumbs"))
app.mount("/", StaticFiles(directory=ROOT / "web", html=True))

if __name__ == "__main__":
    print(f"\n  SCENE FINDER가 켜졌어요: http://127.0.0.1:{PORT}\n  끄려면 이 창을 닫으세요.\n")
    threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
