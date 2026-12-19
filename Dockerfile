FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY workspaces.py access.py app.py editorial.py editorial.css navigation.js github_mcp.py USER_GUIDE.md ./
COPY scripts/seed_memory.py scripts/
COPY static/graphite.jpg static/
COPY data/campaign_history.jsonl data/
COPY .streamlit/config.toml .streamlit/
ENV EDITORIAL_REQUIRE_LOGIN=1
EXPOSE 80
CMD ["sh", "-c", "exec streamlit run app.py --server.headless=true --server.address=0.0.0.0 --server.port=${PORT:-80}"]
