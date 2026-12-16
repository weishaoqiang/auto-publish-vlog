"""Independent local preview. Never open a real publishing session."""

import os
from pathlib import Path

project = Path(__file__).resolve().parents[1]
os.environ["SHIGUANG_HOME"] = str(project / "data" / "trial")


def serve():
    import ai_writer
    import main
    import uvicorn
    import video
    import worker
    from apscheduler.schedulers.background import BackgroundScheduler
    from fastapi.responses import JSONResponse
    from fastapi.staticfiles import StaticFiles
    from migrate import migrate

    migrate()
    main.origins[:] = ["http://127.0.0.1:18764"]

    @main.app.middleware("http")
    async def no_posting(request, call_next):
        if request.url.path.startswith("/api/v1/assistant/"):
            return JSONResponse({"detail": "试用库不支持投稿"}, 403)
        return await call_next(request)

    main.app.mount("/", StaticFiles(directory=project / "frontend" / "dist", html=True))
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(worker.check, "interval", seconds=3)
    scheduler.add_job(ai_writer.tick, "interval", seconds=5, max_instances=1)
    worker.check()
    scheduler.add_job(video.tick, "interval", seconds=3, max_instances=1)
    scheduler.start()
    try:
        uvicorn.run(main.app, host="127.0.0.1", port=18764, access_log=False)
    finally:
        scheduler.shutdown()


if __name__ == "__main__":
    serve()
