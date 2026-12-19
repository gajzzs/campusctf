FROM python:3.12-slim
RUN pip install --no-cache-dir flask==3.1.* gunicorn==23.*
RUN useradd -m app
WORKDIR /app
COPY app.py docs.html ./
USER app
ENV WALLET_DB=/tmp/wallet-v3.db
EXPOSE 5000
# ONE worker on purpose: the per-session cancellation rail lives in memory.
# The gthread pool is what makes the deliberate race reachable.
CMD ["gunicorn", "-w", "1", "--threads", "32", "-b", "0.0.0.0:5000", "app:app"]