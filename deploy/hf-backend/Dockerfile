# LittleMoments API for a public DEMO (Hugging Face Docker Space). Demo data only.
# Build it from the folder made by tools/build_hf_backend.ps1.
FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face runs the container as user 1000
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt cactus-compute==4.3.1

# The Shruti speech model, and the engine that runs it, are downloaded while building
ENV CACTUS_TELEMETRY=0
RUN hf download udgamlabs/Shruti shruti.cact config.json --local-dir /models/shruti
RUN python -c "from cactus.agent import fetch; fetch.fetch_library(dest_dir='/models/cactus')"
# both downloads ran as root: let the app's user read them (the engine is otherwise private to root)
RUN chmod -R a+rX /models

# the app must be able to write its demo database next to the code
COPY --chown=user backend ./backend

ENV ASR_ENABLED=1 \
    ASR_MODEL_PATH=/models/shruti/shruti.cact \
    CACTUS_LIB_PATH=/models/cactus/libcactus.so \
    MINDMOM_DEMO=1

USER user
EXPOSE 7860
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "7860"]
