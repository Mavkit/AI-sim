FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY genesis genesis
COPY tests tests
COPY benchmarks benchmarks
COPY conftest.py .
COPY experiments experiments
USER 10001
ENTRYPOINT ["python","-m","genesis"]
