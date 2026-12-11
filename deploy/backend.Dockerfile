# syntax=docker/dockerfile:1
FROM python:3.13.7-slim AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY backend/requirements.lock ./requirements.lock
# Keep verification tools out of the runtime dependency environment.
RUN python -c "from pathlib import Path; excluded={'pytest','ruff','iniconfig','pluggy','Pygments'}; Path('runtime.lock').write_text(''.join(line for line in Path('requirements.lock').read_text().splitlines(keepends=True) if line.split('==')[0] not in excluded))"
RUN --mount=type=cache,target=/root/.cache/pip python -m venv /opt/venv && /opt/venv/bin/pip install -r runtime.lock
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN printf "setuptools==80.9.0\n" > /build/build-constraints.txt
RUN --mount=type=cache,target=/root/.cache/pip PIP_CONSTRAINT=/build/build-constraints.txt /opt/venv/bin/pip install --no-deps .

FROM python:3.13.7-slim AS runtime
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN groupadd --gid 10001 appuser && useradd --uid 10001 --gid 10001 --no-create-home appuser
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=10 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready', timeout=3)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
