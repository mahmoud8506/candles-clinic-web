# Candles Clinics - local web program, packaged for a container host.
# Python standard library only: no pip install step, no build step.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8771

COPY . .

EXPOSE 8771

# server.py reads HOST and PORT from the environment.
CMD ["python", "server.py"]
