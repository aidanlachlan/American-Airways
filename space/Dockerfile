# Hugging Face Space for the American Airways RAG demo.
# This repo holds only the Dockerfile and a README. The application code is
# cloned from GitHub at build time, so the source lives on GitHub alone.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# Spaces run containers as user 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PORT=7860 \
    PYTHONUNBUFFERED=1
WORKDIR $HOME/app

# Fetching the branch head first changes whenever main changes, so a rebuild
# picks up new commits instead of reusing a cached clone.
ADD https://api.github.com/repos/aidanlachlan/American-Airways/git/refs/heads/main /tmp/main-ref.json
RUN git clone --depth 1 --branch main https://github.com/aidanlachlan/American-Airways.git .

RUN pip install --no-cache-dir -r requirements.txt

EXPOSE 7860
CMD ["python", "app.py"]
