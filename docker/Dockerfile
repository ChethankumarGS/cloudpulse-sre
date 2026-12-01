FROM python:3.12-slim
WORKDIR /app
COPY cloudpulse ./cloudpulse
COPY loadtest ./loadtest
COPY docker/health_server.py ./health_server.py
EXPOSE 8080
CMD ["python", "health_server.py"]
