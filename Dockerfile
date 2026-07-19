# devops-bash-agent
# Build:  docker build -t devops-bash-agent .
# CLI:    docker run -it --env-file .env devops-bash-agent python main.py
# API:    docker run -p 8000:8000 --env-file .env devops-bash-agent
#
# Mount what you want the agent to inspect, read-only where possible:
#   -v /var/log:/var/log:ro -v ~/.kube:/home/agent/.kube:ro

FROM python:3.12-slim

# Diagnostic CLI tools the agent's bash tools rely on
RUN apt-get update && apt-get install -y --no-install-recommends \
    procps iproute2 curl dnsutils \
    && rm -rf /var/lib/apt/lists/*

# Optional: kubectl for the Kubernetes tools
RUN curl -sLo /usr/local/bin/kubectl \
    "https://dl.k8s.io/release/v1.31.0/bin/linux/amd64/kubectl" \
    && chmod +x /usr/local/bin/kubectl

# Run as a low-privilege user — the agent should never need root
RUN useradd --create-home --shell /bin/bash agent
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=agent:agent . .
USER agent

EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
