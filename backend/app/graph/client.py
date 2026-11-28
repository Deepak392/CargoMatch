from neo4j import GraphDatabase
from app.core.config import settings

def driver():
    return GraphDatabase.driver(settings.neo4j_uri, auth=("neo4j", settings.neo4j_password), connection_timeout=3, connection_acquisition_timeout=3, max_transaction_retry_time=0)
