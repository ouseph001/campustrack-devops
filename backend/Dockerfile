FROM python:3.12-alpine

ENV PYTHONUNBUFFERED=1 \
    PORT=5000

WORKDIR /app

# The backend uses only the Python standard library, so there is nothing to install.
COPY src ./src

# Run as an unprivileged user
RUN adduser -D appuser
USER appuser

EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:${PORT}/api/health || exit 1

CMD ["python", "src/server.py"]
