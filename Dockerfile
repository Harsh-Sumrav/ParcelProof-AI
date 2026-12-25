FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends nodejs libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY *.py *.json *.html *.js *.npz *.mp4 ./
RUN python -c "from search import weights;weights()"
USER 10001
ENV PP_BIND=0.0.0.0
EXPOSE 8765
CMD ["python","api.py"]
