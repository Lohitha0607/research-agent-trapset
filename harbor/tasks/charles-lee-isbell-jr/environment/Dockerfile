FROM python:3.12-slim
LABEL task="trapset-charles-lee-isbell-jr"
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
CMD ["/bin/bash"]
