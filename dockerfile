FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir flask requests
COPY app.py index.html ./
EXPOSE 9393
CMD ["python", "app.py"]
