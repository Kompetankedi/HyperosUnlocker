"""
HyperOS Bootloader Unlocker - WebUI Server (FastAPI)
Copyright © 2026 SerdarOnline
"""

import asyncio
import json
import os
import queue
from typing import Any, Dict, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from web_app.core import LOGS_DIR, PROJECT_ROOT, UnlockerService, parse_cookie_string

WEB_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(WEB_DIR, "static")

app = FastAPI(
    title="HyperOS Bootloader Unlocker WebUI",
    version="1.2.0",
    description="Linux/Docker WebUI edition of HyperOS Bootloader Unlocker by SerdarOnline",
)

service = UnlockerService()


class AdvancedSettingsModel(BaseModel):
    failover_attempts: int = 2
    staggered_delay_ms: int = 5
    request_timeout: float = 2.0
    dns_prefetch: bool = True
    ntp_server: str = "pool.ntp.org"
    regions: Dict[str, bool] = {"sgp": True}


class ConfigModel(BaseModel):
    token: str = ""
    user_id: str = ""
    thread_count: int = 10
    feedtime_ms: int = 450
    pre_request_ping_test: bool = False
    advanced_settings: AdvancedSettingsModel = AdvancedSettingsModel()


class CookieParseRequest(BaseModel):
    raw_cookie: str


class TokenCheckRequest(BaseModel):
    token: Optional[str] = None
    user_id: Optional[str] = None


class StartRequest(BaseModel):
    config: Optional[ConfigModel] = None


@app.get("/", response_class=HTMLResponse)
async def index() -> FileResponse:
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/health")
async def health() -> Dict[str, Any]:
    return {"status": "ok", "state": service.state}


@app.get("/api/status")
async def get_status() -> Dict[str, Any]:
    return service.get_status_snapshot(include_logs=True)


@app.post("/api/config")
async def save_config(payload: ConfigModel) -> Dict[str, Any]:
    saved = service.save_config(payload.model_dump())
    service.add_log("✅ Ayarlar kaydedildi", "success")
    return {"success": True, "config": saved}


@app.post("/api/parse-cookie")
async def api_parse_cookie(payload: CookieParseRequest) -> Dict[str, Any]:
    parsed = parse_cookie_string(payload.raw_cookie)
    if not parsed["token"] and not parsed["user_id"]:
        return {
            "success": False,
            "message": "Metin içinde new_bbs_serviceToken veya userId bulunamadı.",
            "token": None,
            "user_id": None,
        }
    return {
        "success": True,
        "token": parsed["token"],
        "user_id": parsed["user_id"],
    }


@app.post("/api/check-token")
async def api_check_token(payload: TokenCheckRequest) -> Dict[str, Any]:
    return await asyncio.to_thread(service.check_token_state, payload.token, payload.user_id)


@app.post("/api/optimize")
async def api_optimize() -> Dict[str, Any]:
    return await asyncio.to_thread(service.auto_optimize)


@app.post("/api/start")
async def api_start(payload: Optional[StartRequest] = None) -> JSONResponse:
    override = payload.config.model_dump() if payload and payload.config else None
    ok, msg = service.start(test_mode=False, override_config=override)
    if not ok:
        return JSONResponse({"success": False, "message": msg}, status_code=400)
    return JSONResponse({"success": True, "message": msg})


@app.post("/api/test")
async def api_test(payload: Optional[StartRequest] = None) -> JSONResponse:
    override = payload.config.model_dump() if payload and payload.config else None
    ok, msg = service.start(test_mode=True, override_config=override)
    if not ok:
        return JSONResponse({"success": False, "message": msg}, status_code=400)
    return JSONResponse({"success": True, "message": msg})


@app.post("/api/stop")
async def api_stop() -> JSONResponse:
    ok, msg = service.stop()
    if not ok:
        return JSONResponse({"success": False, "message": msg}, status_code=400)
    return JSONResponse({"success": True, "message": msg})


@app.post("/api/logs/clear")
async def api_clear_logs() -> Dict[str, Any]:
    service.clear_logs()
    return {"success": True}


@app.get("/api/logs/files")
async def api_list_log_files() -> Dict[str, Any]:
    return {"files": service.list_log_files()}


@app.get("/api/logs/download/{filename}")
async def api_download_log(filename: str) -> FileResponse:
    safe_name = os.path.basename(filename)
    if not safe_name.endswith(".log") or safe_name != filename:
        raise HTTPException(status_code=400, detail="Geçersiz dosya adı")
    full_path = os.path.join(LOGS_DIR, safe_name)
    if not os.path.isfile(full_path):
        raise HTTPException(status_code=404, detail="Log dosyası bulunamadı")
    return FileResponse(full_path, media_type="text/plain; charset=utf-8", filename=safe_name)


@app.get("/api/events")
async def api_events(request: Request) -> StreamingResponse:
    q = service.subscribe()

    async def event_stream():
        try:
            initial = service.get_status_snapshot(include_logs=False)
            yield f"event: status\ndata: {json.dumps(initial, ensure_ascii=False)}\n\n"

            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.to_thread(q.get, True, 15.0)
                    yield f"event: {item['event']}\ndata: {json.dumps(item['data'], ensure_ascii=False)}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            service.unsubscribe(q)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/assets/forum_logo.png")
async def forum_logo() -> FileResponse:
    path = os.path.join(PROJECT_ROOT, "forum_logo.png")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Logo bulunamadı")
    return FileResponse(path, media_type="image/png")


@app.get("/assets/xiaomi.ico")
async def app_icon() -> FileResponse:
    path = os.path.join(PROJECT_ROOT, "xiaomi.ico")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Icon bulunamadı")
    return FileResponse(path, media_type="image/x-icon")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
