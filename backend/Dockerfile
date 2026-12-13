FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/opt/hf PIP_DEFAULT_TIMEOUT=60
COPY requirements.txt requirements-ml.txt ./
# Core dependencies, then CPU-only PyTorch (avoids multi-GB CUDA wheels), then sentence-transformers.
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-ml.txt && useradd -m cargo
# Download all-MiniLM-L6-v2 at build time so the containers never fetch models at runtime.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" \
 && chmod -R a+rX /opt/hf
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
COPY requirements-push.txt ./
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-push.txt
COPY . .
USER cargo
