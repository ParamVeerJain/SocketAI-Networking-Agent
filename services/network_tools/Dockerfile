FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    nmap iputils-ping traceroute mtr-tiny dnsutils net-tools iproute2 \
    graphviz tcpdump curl wireless-tools iw nftables iptables \
    openssl ca-certificates whois ndisc6 build-essential \
    && rm -rf /var/lib/apt/lists/*
COPY services/network_tools/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared /app/shared
COPY services/network_tools/app /app/app
ENV PYTHONPATH=/app
EXPOSE 8004
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]