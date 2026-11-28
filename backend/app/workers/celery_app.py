from celery import Celery
from app.core.config import settings
app = Celery("cargomatch", broker=settings.redis_url, backend=settings.redis_url, include=["app.workers.tasks"])
app.conf.update(task_serializer="json", result_serializer="json", accept_content=["json"], result_expires=300, broker_connection_retry_on_startup=True)
