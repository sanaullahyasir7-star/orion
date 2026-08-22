# bootstrap_phase12.py - Run once, then delete.
from pathlib import Path

# --- 1. Dockerfile (built in GitHub's cloud, never locally) --------------------
Path("Dockerfile").write_text('''
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app/src
COPY src ./src
RUN pip install --no-cache-dir \\
    fastapi "uvicorn[standard]" sqlalchemy pydantic pydantic-settings \\
    pyjwt "passlib[bcrypt]" "bcrypt==4.0.1" psycopg2-binary rank_bm25 openai
EXPOSE 8000
CMD ["uvicorn", "orion.api:app", "--host", "0.0.0.0", "--port", "8000"]
'''.lstrip(), encoding="utf-8")

Path(".dockerignore").write_text('''
.venv
__pycache__
*.pyc
.git
.pytest_cache
orion_local.db
tests
'''.lstrip(), encoding="utf-8")
print("Wrote Dockerfile and .dockerignore")

# --- 2. CI/CD workflow ------------------------------------------------------------
gh_dir = Path(".github/workflows")
gh_dir.mkdir(parents=True, exist_ok=True)
(gh_dir / "deploy.yml").write_text('''
name: deploy

on:
  push:
    branches: [main]

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Build and push image to GHCR
        uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          tags: orion:latest
          outputs: type=docker,dest=/tmp/orion.tar

      - name: Azure login
        if: ${{ secrets.AZURE_CREDENTIALS != '' }}
        uses: azure/login@v2
        with:
          creds: ${{ secrets.AZURE_CREDENTIALS }}

      - name: Deploy to Azure Container Apps
        if: ${{ secrets.AZURE_CREDENTIALS != '' }}
        run: |
          az containerapp update \\
            --name orion-api \\
            --resource-group orion-rg \\
            --image ghcr.io/${{ github.repository }}:latest
'''.lstrip(), encoding="utf-8")
print("Wrote deploy.yml")

# --- 3. Deployment docs with cost analysis -----------------------------------------
Path("docs/DEPLOYMENT.md").write_text('''
# ORION Azure Deployment

## Architecture
- GitHub Actions builds the image (cloud build, never local).
- Azure Container Apps (consumption) runs the API.
- Azure PostgreSQL Flexible Server (B1ms) stores state.

## Monthly cost estimate
| Resource | Tier | Est. cost |
| -------- | ---- | --------- |
| Container Apps | Consumption (free grant) | ~$0-2 |
| Postgres Flexible | B1ms 1vCPU/2GB | ~$13-15 |
| Postgres storage | ~5 GB | ~$1-2 |
| **Total** | | **~$20/mo** |

Cost kill-switch: `az postgres flexible-server stop -g orion-rg -n <db-name>`
(while stopped, compute cost is $0).

## One-time Azure setup (verify flags against your az version)