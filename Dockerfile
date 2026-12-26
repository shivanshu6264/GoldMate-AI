FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY goldmate/ goldmate/
COPY tests/ tests/
COPY verify.py .
CMD ["python","-m","uvicorn","goldmate.api:create_app","--factory","--host","0.0.0.0","--port","8000"]
