FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY angela_public ./angela_public
COPY personas ./personas
COPY docs ./docs

RUN pip install --no-cache-dir -e .

ENV ANGELA_DATA_DIR=/data
ENV ANGELA_MOCK=1
EXPOSE 8090

CMD ["angela", "serve", "--host", "0.0.0.0", "--port", "8090"]
