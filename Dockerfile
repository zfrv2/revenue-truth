FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONPATH=/app/src
RUN python -m revenue_truth demo && useradd app && chown -R app /app/data
USER app
EXPOSE 8000
CMD ["uvicorn", "revenue_truth.api:app", "--host", "0.0.0.0", "--port", "8000"]
