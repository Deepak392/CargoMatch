from app.workers.celery_app import app

@app.task(name="cargomatch.ping")
def ping():
    return "pong"
