from pathlib import Path
from contextlib import asynccontextmanager
import asyncio

from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException
from urllib.parse import urlsplit
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from backend.domain.game import GameError
from backend.api.game import router as game_router
from backend.api.auth import router as auth_router
from backend.services.auth import AuthError
from backend.infra.auth_repository import DatabaseConfigError
from backend.infra.game_history_repository import HistoryError
import pymysql

from backend.api.health import router as health_router
from backend.services import game as game_service

# A configured process environment takes precedence over the local file.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await game_service.restore_rooms()
    task = asyncio.create_task(game_service.monitor_connections()) if game_service.history_enabled() else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


app = FastAPI(title="RIVER Hold'em API", version="0.1.0", lifespan=lifespan)
app.include_router(health_router)
app.include_router(game_router)
app.include_router(auth_router)

@app.middleware("http")
async def protect_mutations(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("origin")
        host = request.headers.get("host", "")
        if request.headers.get("x-river-request") != "1" or (origin and (urlsplit(origin).scheme not in ("http", "https") or urlsplit(origin).netloc != host)):
            return JSONResponse(status_code=403, content={"error": "요청 출처를 확인해 주세요."})
    return await call_next(request)

@app.exception_handler(DatabaseConfigError)
@app.exception_handler(pymysql.MySQLError)
async def database_error(request: Request, error: Exception):
    return JSONResponse(status_code=503, content={"error": "MySQL 연결 또는 저장소 설정을 확인해 주세요."})

@app.exception_handler(AuthError)
async def auth_error(request: Request, error: AuthError):
    return JSONResponse(status_code=error.status, content={"error": str(error)})

@app.exception_handler(HistoryError)
async def history_error(request: Request, error: HistoryError):
    return JSONResponse(status_code=409, content={"error": str(error)})

@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException):
    return JSONResponse(status_code=error.status_code, content={"error": str(error.detail)})

@app.exception_handler(GameError)
async def game_error(request: Request, error: GameError):
    status = 404 if str(error) == '방을 찾을 수 없습니다.' else 400
    return JSONResponse(status_code=status, content={'error': str(error)})

# Serve the built React client when running the production-style server.
dist = Path(__file__).resolve().parent.parent / 'dist'
if (dist / 'assets').is_dir():
    app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')

@app.get('/', include_in_schema=False)
async def frontend():
    if not (dist / 'index.html').exists():
        return JSONResponse(status_code=503, content={'error': '먼저 프런트엔드를 빌드해 주세요.'})
    return FileResponse(dist / 'index.html')
