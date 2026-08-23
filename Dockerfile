FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app/src
COPY src ./src
RUN pip install --no-cache-dir fastapi "uvicorn[standard]" sqlalchemy pydantic pydantic-settings pyjwt "passlib[bcrypt]" "bcrypt==4.0.1" psycopg2-binary rank_bm25 openai python-multipart
EXPOSE 8000
CMD ["uvicorn", "orion.api:app", "--host", "0.0.0.0", "--port", "8000"]