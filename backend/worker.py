from apscheduler.schedulers.blocking import BlockingScheduler
from core import data
from schedules import tick


def check():
    tick()
    (data / "heartbeat").touch()


if __name__ == "__main__":
    scheduler = BlockingScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(check, "interval", seconds=3, max_instances=1, coalesce=True)
    check()
    scheduler.start()
