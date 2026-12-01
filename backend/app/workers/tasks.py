from app.workers.celery_app import app

@app.task(name="cargomatch.ping")
def ping():
    return "pong"


@app.task(name='cargomatch.reindex', autoretry_for=(ConnectionError, TimeoutError), retry_backoff=True, max_retries=3)
def reindex():
    """Background index refresh (NFR-PERF-02): chunks -> embeddings -> graph projection."""
    from app.retrieval.index import run
    return run('all')
