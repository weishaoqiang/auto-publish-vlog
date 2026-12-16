import ai_writer
import video
from apscheduler.schedulers.blocking import BlockingScheduler
from core import data
from schedules import tick


def check():
    tick()
    (data / "heartbeat").touch()


if __name__ == "__main__":
    scheduler = BlockingScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(check, "interval", seconds=3, max_instances=1, coalesce=True)
    scheduler.add_job(
        ai_writer.tick, "interval", seconds=5, max_instances=1, coalesce=True
    )
    check()
    scheduler.add_job(video.tick, "interval", seconds=3, max_instances=1)
    scheduler.start()
