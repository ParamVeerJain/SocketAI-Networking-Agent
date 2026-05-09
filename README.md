# SocketAI

A multi-agent networking copilot in your terminal. Diagnose connectivity, audit DNS/TLS, fingerprint services, test APIs, and analyze performance — all through a Claude-Code-style chat interface backed by a microservices stack on Docker.

```
you ▸ why is github.com slow?
┌── socketai · performance ───────────────────────────────────────────────┐
│ DNS 12ms · TCP 38ms · TLS 95ms · TTFB 142ms · total 287ms              │
│ TLS handshake is dominating. Origin is healthy.                         │
│ Action: check if 0-RTT or session resumption is enabled.                │
└─────────────────────────────────────────────────────────────────────────┘
route=performance · tools=['http_timing_breakdown'] · tokens 1834→412
```

---

## Table of Contents

1. [What it does](#what-it-does)
2. [Architecture](#architecture)
3. [Directory structure](#directory-structure)
4. [Prerequisites](#prerequisites)
5. [Installation — Windows](#installation--windows)
6. [Installation — macOS / Linux](#installation--macos--linux)
7. [CLI reference](#cli-reference)
8. [The 8 agents](#the-8-agents)
9. [The 44 tools](#the-44-tools)
10. [Memory architecture](#memory-architecture)
11. [Containers, ports & environment](#containers-ports--environment)
12. [HTTP API endpoints](#http-api-endpoints)
13. [Configuration](#configuration)
14. [Test queries](#test-queries)
15. [Troubleshooting](#troubleshooting)

---

## What it does

SocketAI is a **hierarchical multi-agent system** built on LangGraph. A cheap supervisor LLM routes each user message to one of seven specialist worker agents, each with a focused toolkit. The system has four layers of memory (working, episodic, semantic, procedural) so it remembers facts across sessions and learns which tools work.

You interact with it through a Rich-powered terminal CLI (`socketai`) that talks to a FastAPI gateway. Behind the gateway, six microservices run in Docker containers. Sessions persist in MongoDB; semantic facts live in SQLite; episodic memory in ChromaDB.

**Core capabilities:**
- Network diagnostics — ping, MTR, traceroute, MTU discovery, dual-stack, ASN/GeoIP
- DNS deep audit — full records, DNSSEC validation, SPF/DKIM/DMARC analysis, propagation
- TLS inspection — handshake details, cert chain, expiry, weak protocols/ciphers, CT logs
- Reconnaissance — port scanning, banner grabbing, subdomain enumeration, tech fingerprinting, WAF detection
- API security — HTTP probing, endpoint fuzzing, security header audit, CORS, JWT analysis, rate-limit testing
- Performance — DNS/TCP/TLS/TTFB timing breakdown, bandwidth, jitter, packet capture, retransmissions
- Local system — routing table, ARP, interfaces, listening sockets, processes, firewall rules, WiFi scan
- Whitelisted shell — run safe networking binaries
- Resumable chat sessions like ChatGPT/Claude
- Cross-session memory of user facts (your OS, home network, preferences) and tool habits

---

## Architecture

```
┌─────────────────────────┐
│  CLI (rich, prompt-tk)  │  ← snaps webcam → face_recog (mocked)
└────────────┬────────────┘
             │ HTTP :8000
┌────────────▼────────────────────────────────────────────────┐
│  GATEWAY (FastAPI)                                          │
│  Auth, validation, routing                                  │
└──┬──────────┬─────────────┬───────────────────────────┬─────┘
   │          │             │                           │
   ▼          ▼             ▼                           ▼
┌──────┐  ┌─────────┐  ┌──────────┐              ┌──────────────┐
│CHAT  │  │MEMORY   │  │  AGENT   │ ←tools──────►│NETWORK_TOOLS │
│Mongo │  │Chroma + │  │LangGraph │              │  44 tools    │
│:8002 │  │SQLite + │  │ :8001    │              │   :8004      │
│      │  │JSON     │  │          │              │              │
│      │  │ :8003   │  │Supervisor│              │  nmap, dns,  │
│      │  │         │  │+ workers │              │  scapy, tls  │
└──────┘  └─────────┘  └──────────┘              └──────────────┘
```

**Hierarchical agent design:**

```
                     [SUPERVISOR]
                  llama-3.1-8b-instant
                   (Groq, JSON mode)
       ┌──────┬──────┬──────┴──────┬─────────────┬──────────────┐
       ▼      ▼      ▼             ▼             ▼              ▼
  GeneralChat  NetDiag  DNS_TLS  Recon   API_Security  Performance  CmdExec
   8b-instant  70b      70b      70b     70b           70b          70b
   no tools    17 tools 9 tools  9 tools 8 tools       8 tools      9 tools
```

The supervisor only routes (uses cheap model). Workers do the real work with focused toolkits (use the powerful model). This keeps cost down — ~60% of typical conversation traffic stays on the cheap model.

---

## Directory structure

```
socketai/
├── docker-compose.yml              # 6-service stack
├── .env.example                    # template for API keys + config
├── .env                            # ← you create from .env.example
├── install.sh                      # one-shot installer (Linux/macOS)
├── install.ps1                     # one-shot installer (Windows)
├── README.md                       # this file
│
├── shared/                         # code shared by all services
│   ├── __init__.py
│   ├── logger.py                   # rich logger + token-count log_qna()
│   └── schemas.py                  # cross-service Pydantic models
│
├── services/                       # microservices, one folder each
│   ├── gateway/                    # FastAPI public entry point
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── __init__.py
│   │       ├── main.py             # FastAPI app + healthcheck
│   │       ├── config.py
│   │       ├── schemas.py
│   │       └── routers/
│   │           ├── __init__.py
│   │           ├── chat.py         # POST /api/chat → forwards to agent
│   │           └── sessions.py     # session CRUD → forwards to chat svc
│   │
│   ├── agent/                      # the brain (LangGraph)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── __init__.py
│   │       ├── main.py             # FastAPI /invoke endpoint
│   │       ├── config.py           # env-driven settings
│   │       ├── llm.py              # supervisor_llm + worker_llm factories
│   │       ├── auth/
│   │       │   ├── __init__.py
│   │       │   └── face_recognition.py   # mocked black box (always True)
│   │       ├── memory/
│   │       │   ├── __init__.py
│   │       │   ├── manager.py      # MemoryClient + ChatClient (HTTP)
│   │       │   └── working.py      # window trim + summarization
│   │       ├── tools/
│   │       │   ├── __init__.py
│   │       │   └── remote_tools.py # 44 @tool wrappers + 7 toolkits
│   │       └── graph/
│   │           ├── __init__.py
│   │           ├── state.py        # SocketAIState TypedDict
│   │           ├── supervisor.py   # JSON-mode router
│   │           ├── builder.py      # graph wiring + prepare/finalize nodes
│   │           └── agents/
│   │               ├── __init__.py
│   │               ├── general_chat.py
│   │               ├── network_diagnostic.py
│   │               ├── dns_tls.py
│   │               ├── recon.py
│   │               ├── api_security.py
│   │               ├── performance.py
│   │               └── command_executor.py
│   │
│   ├── chat/                       # MongoDB session storage
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── __init__.py
│   │       ├── main.py
│   │       ├── db.py
│   │       ├── models.py
│   │       └── routes.py
│   │
│   ├── memory/                     # 4-layer memory service
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── __init__.py
│   │       ├── main.py
│   │       ├── episodic.py         # ChromaDB
│   │       ├── semantic.py         # SQLite
│   │       ├── procedural.py       # JSON file
│   │       └── extractor.py        # cheap-LLM fact extractor
│   │
│   └── network_tools/              # all real network operations
│       ├── Dockerfile
│       ├── requirements.txt
│       └── app/
│           ├── __init__.py
│           ├── main.py
│           ├── routes.py           # 44 endpoints
│           └── tools/
│               ├── __init__.py
│               ├── command.py      # cross-OS whitelisted shell
│               ├── process.py      # processes, sockets, routing, ARP, fw, iface, wifi
│               ├── connectivity.py # ping, traceroute, MTU, dual-stack, TCP probe
│               ├── path.py         # ASN, GeoIP, MTR, anycast detection
│               ├── dns_audit.py    # records + propagation
│               ├── dns_security.py # DNSSEC, SPF/DKIM/DMARC
│               ├── tls.py          # cert chain, weak proto/cipher, CT logs
│               ├── recon.py        # port scan, banner, fingerprint, WAF
│               ├── subdomain.py    # crt.sh + DNS bruteforce
│               ├── http_fuzzer.py  # endpoint fuzz + bypass attempts
│               ├── security_headers.py
│               ├── jwt_tools.py
│               ├── performance.py  # timing breakdown, bandwidth, jitter
│               ├── packet.py       # scapy capture + retrans analysis
│               ├── topology.py     # networkx + graphviz
│               ├── bandwidth.py    # ARIMA forecasting
│               └── api_tester.py   # collection runner
│
├── socketai-cli/                   # the pip-installable CLI package
│   ├── pyproject.toml
│   └── socketai/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py                  # Typer commands + interactive REPL
│       ├── client.py               # gateway HTTP client
│       ├── face.py                 # webcam capture (mocked verifier)
│       ├── stack.py                # docker compose helpers
│       ├── ui.py                   # rich rendering helpers
│       └── config.py               # ~/.config/socketai persistence
│
└── data/                           # auto-created on first run, persisted
    ├── mongo/                      # mongodb data files
    ├── chroma/                     # episodic vector store
    ├── sqlite/                     # semantic memory db
    └── procedural/                 # tool habits json
```

---

## Prerequisites

| Component | Min version | Notes |
|---|---|---|
| Docker | 24.0+ | Docker Desktop on Windows/macOS, Docker Engine on Linux |
| Python | 3.10+ | Only needed on the host, for the CLI |
| Groq API key | — | Free tier works. https://console.groq.com |
| 8 GB RAM | — | Recommended for smooth container operation |
| 5 GB disk | — | First-time image builds |

---

## Installation — Windows

### Step 1 — Verify prerequisites

Open **PowerShell** (regular user, not Administrator) and run:

```powershell
docker --version       # 24.0+
python --version       # 3.10+
docker info            # daemon must be running (Docker Desktop tray icon solid)
```

If `python` isn't found, install from python.org and tick **Add Python to PATH** during setup.

### Step 2 — Allow local scripts (one time)

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Press `Y` to confirm.

### Step 3 — Get the project

```powershell
mkdir -Force $env:USERPROFILE\Projects | Out-Null
cd $env:USERPROFILE\Projects
git clone <your-repo-url> socketai
cd socketai
```

### Step 4 — Configure environment

```powershell
Copy-Item .env.example .env
notepad .env
```

In Notepad, paste your Groq key:
```
GROQ_API_KEY=gsk_your_real_key_here
```

Save and close.

### Step 5 — Run the installer

```powershell
.\install.ps1
```

The script:
1. Verifies Python and Docker are installed
2. Installs `pipx` (Python tool manager)
3. Installs the `socketai` CLI globally
4. Configures it to find your project folder

### Step 6 — Open a new PowerShell window

PATH changes don't apply to the current shell. Close it. Open a fresh PowerShell. `cd` back into your project folder.

### Step 7 — Bring up the stack

```powershell
socketai start
```

First time: this builds 6 Docker images. Expect 3–6 minutes. Subsequent starts take ~10 seconds.

### Step 8 — Verify

```powershell
socketai status                 # all 6 services Up
socketai chat "hello"           # should reply
```

---

## Installation — macOS / Linux

### Step 1 — Verify prerequisites

```bash
docker --version       # 24.0+
python3 --version      # 3.10+
docker info            # daemon must respond
```

**Linux only:** if `docker info` says permission denied, add yourself to the docker group:

```bash
sudo usermod -aG docker $USER
# Log out and back in (or run `newgrp docker`)
```

### Step 2 — Get the project

```bash
mkdir -p ~/projects && cd ~/projects
git clone <your-repo-url> socketai
cd socketai
```

### Step 3 — Configure environment

```bash
cp .env.example .env
nano .env         # paste GROQ_API_KEY=gsk_..., Ctrl+O, Enter, Ctrl+X
```

### Step 4 — Run the installer

```bash
chmod +x install.sh
./install.sh
```

### Step 5 — Reload shell

```bash
exec $SHELL                # or just close and reopen the terminal
```

### Step 6 — Bring up the stack

```bash
socketai start
socketai status
socketai chat "hello"
```

---

## CLI reference

| Command | What it does | Example |
|---|---|---|
| `socketai` | Interactive chat. Auto-resumes last session. | `socketai` |
| `socketai --new` | Force a brand-new session. | `socketai --new` |
| `socketai --resume <id>` | Jump into a specific session. | `socketai --resume 7f8d...` |
| `socketai chat "msg"` | One-shot. Send one message, print reply, exit. | `socketai chat "ping 1.1.1.1"` |
| `socketai chat "msg" -s <id>` | One-shot inside a specific session. | `socketai chat "and now?" -s 7f8d` |
| `socketai sessions` | List all sessions in a numbered table. | `socketai sessions` |
| `socketai resume <id>` | Resume interactive at a specific session. | `socketai resume 7f8d...` |
| `socketai history <id>` | Print full transcript of a session and exit. | `socketai history 7f8d...` |
| `socketai start` | Build and start all containers. | `socketai start` |
| `socketai stop` | Stop all containers (data persists). | `socketai stop` |
| `socketai status` | Show container states. | `socketai status` |
| `socketai logs` | Tail logs for all services. | `socketai logs` |
| `socketai logs <svc>` | Tail one service. | `socketai logs agent` |
| `socketai config --show` | Print current config. | `socketai config --show` |
| `socketai config --gateway URL` | Point CLI at a different gateway. | `socketai config --gateway http://192.168.1.10:8000` |
| `socketai config --user NAME` | Change the user_id sent in requests. | `socketai config --user veer` |
| `socketai config --stack-dir DIR` | Tell CLI where the compose file is. | `socketai config --stack-dir D:\socketai` |
| `socketai config --no-auto-start` | Don't auto-start docker on launch. | `socketai config --no-auto-start` |

### REPL shortcuts (typed at the prompt)

| Input | Meaning |
|---|---|
| `:n` or `/new` | Start a new session |
| `:s` or `/sessions` | List sessions in a table |
| `:r` or `/resume` | List, prompt for `#`, jump in (replays last 10 msgs) |
| `:h` or `/history` | Print full history of current session |
| `:h 3` | Print full history of session #3 from listing |
| `:d` or `/delete` | Delete current session |
| `:q` or `/exit` | Quit |

### Footer line — your debug surface

After every reply you'll see:

```
route=network_diagnostic · tools=['ping_host', 'asn_lookup'] · tokens in=1834 out=412 total=2246
```

- **route** = which agent the supervisor selected
- **tools** = which tools that agent actually called
- **tokens** = input + output for this single QnA pair

### PowerShell quoting tip

PowerShell parses `"...\"..."\"..."` differently than bash. For queries with embedded JSON, **wrap the whole thing in single quotes**:

```powershell
# Wrong (PowerShell breaks on embedded quotes):
socketai chat "POST {\"name\":\"test\"} to https://httpbin.org/post"

# Right:
socketai chat 'POST {"name":"test"} to https://httpbin.org/post'
```

---

## The 8 agents

| # | Agent | Model | Toolkit size | What it handles |
|---|---|---|---|---|
| 1 | `supervisor` | llama-3.1-8b-instant | — | Routes each turn to ONE worker via JSON-mode structured output |
| 2 | `general_chat` | llama-3.1-8b-instant | 0 | Greetings, conceptual questions, theory |
| 3 | `network_diagnostic` | llama-3.3-70b-versatile | 17 | Connectivity, latency, routing, local system |
| 4 | `dns_tls` | llama-3.3-70b-versatile | 9 | DNS, DNSSEC, email auth, TLS, certs |
| 5 | `recon` | llama-3.3-70b-versatile | 9 | Port scan, banners, subdomain enum, fingerprinting |
| 6 | `api_security` | llama-3.3-70b-versatile | 8 | HTTP probing, headers, CORS, JWT, rate-limit |
| 7 | `performance` | llama-3.3-70b-versatile | 8 | Timing, bandwidth, jitter, packet capture |
| 8 | `command_executor` | llama-3.3-70b-versatile | 9 | Whitelisted shell ("run X") |

The supervisor uses Groq's JSON mode (server-side validated) for reliable structured output. Workers use ReAct (think → act → observe → think) via `langgraph.prebuilt.create_react_agent`.

---

## The 44 tools

Each tool is exposed as a FastAPI endpoint on the `network_tools` service and wrapped as a LangChain `@tool` in the agent service.

### Connectivity & Path (10)

| Tool | What it does |
|---|---|
| `ping_host(host, count)` | ICMP ping; returns loss%, RTT min/avg/max/stdev |
| `traceroute_host(host)` | Hop-by-hop path; uses `tracert` on Windows, `traceroute` elsewhere |
| `mtr_continuous(host, cycles)` | Rolling probe — per-hop loss + jitter over N cycles. **Best tool for flaky paths.** |
| `mtu_discover(host)` | Binary-searches path MTU using DF-bit pings |
| `dual_stack(host)` | Tests IPv4 + IPv6 reachability separately |
| `tcp_connect(host, port)` | Plain TCP probe (when ICMP is blocked) |
| `asn_lookup(ip)` | IP → ASN/Org/Prefix/Country via Team Cymru DNS |
| `ip_geo(ip)` | Geolocation via ip-api.com |
| `reverse_dns(ip)` | PTR lookup |
| `anycast_detect(host)` | Compares answers across resolvers; flags CDN/anycast |

### DNS (4)

| Tool | What it does |
|---|---|
| `dns_audit(domain)` | All record types: A/AAAA/MX/NS/TXT/CNAME/SOA/CAA |
| `dns_propagation(domain, type)` | Compares answers from Cloudflare/Google/Quad9/OpenDNS |
| `dnssec_validate(domain)` | Walks DNSSEC chain (DS, DNSKEY, AD bit) |
| `email_auth(domain)` | SPF lookup count + DMARC policy + DKIM selector discovery |

### TLS & Certificates (3)

| Tool | What it does |
|---|---|
| `tls_inspect(host, port)` | Handshake + cert: subject, issuer, SAN, expiry, signature alg |
| `tls_vuln_check(host, port)` | Probes each TLS version individually; flags SSLv3/1.0/1.1, weak ciphers |
| `ct_log_search(domain)` | Searches crt.sh — surfaces all hostnames ever issued certs |

### Reconnaissance (6)

| Tool | What it does |
|---|---|
| `port_scan(target, ports)` | Nmap TCP scan with version detection |
| `quick_port_sweep(target)` | Lightweight common-port sweep (no nmap) |
| `banner_grab(host, port)` | Service banner via raw TCP |
| `fingerprint_stack(url)` | Detects server, framework, CDN, JS framework |
| `waf_detect(url)` | Probes with benign + suspicious payloads; identifies WAF brand |
| `subdomain_enum(domain, limit)` | crt.sh + DNS bruteforce against 200-word list |

### HTTP & API (7)

| Tool | What it does |
|---|---|
| `http_request(method, url, headers, body)` | Postman-style one-shot; returns status, headers, body preview |
| `http_fuzz(base_url)` | Discovers hidden paths + tests auth-bypass header tricks |
| `rate_limit_probe(url, n)` | Bursts N requests; reports 429s and `Retry-After` |
| `security_headers_audit(url)` | Grades hardening (HSTS, CSP, XFO, etc.) on 0–100 |
| `cors_test(url, origin)` | Probes ACAO/ACAC across multiple origins; flags misconfigs |
| `jwt_inspect(token)` | Decodes header + payload; flags `alg=none`, weak claims, expiry |
| `jwt_brute_hs256(token)` | Tries small wordlist of common HS256 secrets |

### Performance (4)

| Tool | What it does |
|---|---|
| `http_timing_breakdown(url)` | Manual DNS / TCP / TLS / TTFB phase timing |
| `bandwidth_estimate(url, max_seconds)` | Streaming download throughput in Mbps |
| `jitter_measure(host, count)` | Repeated TCP-connect RTTs; reports stdev + jitter score |
| `bandwidth_forecast(samples, capacity_mbps)` | ARIMA/Holt-Winters projection of saturation date |

### Packet (2)

| Tool | What it does |
|---|---|
| `packet_capture(bpf_filter, seconds)` | Scapy sniff; counts by protocol + top talkers |
| `retrans_analyze(seconds)` | Detects TCP retransmissions on the wire |

### Local System (8)

| Tool | What it does |
|---|---|
| `list_processes()` | Processes with their listening sockets and active connections |
| `system_health()` | CPU%, mem%, network counters, drops, errors |
| `routing_table()` | `ip route` / `route print` / `netstat -rn` (cross-OS) |
| `arp_table()` | ARP / IP neighbor cache |
| `listening_sockets()` | All listening sockets with owning PID |
| `firewall_rules()` | iptables / nftables / pf / netsh advfirewall (cross-OS) |
| `interface_stats()` | Per-NIC IPs, MTU, speed, byte counters, errors, drops |
| `wifi_scan()` | iw/iwlist (Linux) / airport (macOS) / netsh (Windows) |

### Command (1)

| Tool | What it does |
|---|---|
| `run_command(argv)` | Runs a whitelisted binary. Allowed: ping, traceroute, mtr, nslookup, dig, host, ip, ifconfig, ipconfig, netstat, ss, arp, iw, iwlist, nmap, curl, wget, route, openssl, iptables, nft, netsh, pfctl, airport |

> **Container scope note:** local-system tools observe the **container's** view, not your host. Inside Docker Desktop on Windows/macOS, that means the Linux VM's view. For host-level scans you'd add a separate native host_agent — out of scope for v1.

---

## Memory architecture

SocketAI has **four memory layers** working together:

| Layer | Storage | Scope | Updated when | Why |
|---|---|---|---|---|
| **Working** | LangGraph state | Current turn | Every tick | Last N messages verbatim, with summarization above token budget |
| **Episodic** | ChromaDB | All past chats | After every turn | Vector-searchable history; top-K retrieved per turn |
| **Semantic** | SQLite | Durable user facts | After every user msg | Stable info: name, OS, home network, preferences |
| **Procedural** | JSON file | Tool stats | After every tool call | Success/failure rates fed to supervisor |

Plus **Archive**: every message is saved to MongoDB for UI display and full-history view.

### How a turn flows

```
1. CLI sends {session_id, user_id, message}
2. Gateway → Agent /invoke
3. prepare_node:
   • Load semantic facts from SQLite
   • Load procedural habits from JSON
   • Recall top-4 episodic memories from Chroma
   • Pull last 16 messages from Mongo
   • If context > MAX_CONTEXT_TOKENS, summarize older
4. supervisor: 8B model picks one of 7 workers (JSON mode)
5. worker: ReAct loop — call tools as needed → final answer
6. finalize_node:
   • Save Q&A to Mongo
   • Push both turns to Chroma episodic
   • Run extractor — durable facts only → SQLite
7. Response returned with usage stats
```

### How facts graduate to semantic memory

The extractor is a cheap-LLM call after each user message asking "are there durable facts here?" with strict structured output:

- ✅ "I run Linux at home and use Vim" → upsert `{environment: os: Linux, preference: editor: Vim}`
- ✅ "my home network is 10.0.0.0/24" → upsert `{environment: home_network: 10.0.0.0/24}`
- ❌ "what's the weather today" → nothing extracted (transient)
- ❌ "ping 1.1.1.1" → nothing extracted (transient task)

Only facts with confidence ≥ 0.7 are stored.

### Token-budget management

To prevent context blowup over long conversations:

1. `WORKING_WINDOW=8` — only the last 8 messages are kept verbatim
2. If total token estimate > `MAX_CONTEXT_TOKENS=6000`, older messages are summarized into a single block by the cheap model
3. Episodic recall returns only `EPISODIC_TOP_K=4` snippets per turn
4. Semantic facts are a compressed bullet list, not raw conversation

Effective context size stays under ~7K tokens regardless of session length.

---

## Containers, ports & environment

| Container | Image | Port (host:cont) | Role |
|---|---|---|---|
| `socketai_gateway` | python:3.11-slim | 8000:8000 | Public FastAPI entry point |
| `socketai_agent` | python:3.11-slim | — (internal :8001) | LangGraph multi-agent brain |
| `socketai_chat` | python:3.11-slim | — (internal :8002) | MongoDB chat persistence |
| `socketai_memory` | python:3.11-slim | — (internal :8003) | 4-layer memory orchestrator |
| `socketai_network_tools` | python:3.11-slim | — (internal :8004) | All real network operations |
| `socketai_mongo` | mongo:7 | 27017:27017 | Session + message storage |

Only the gateway and Mongo are exposed to your host. All other services are reachable only on the internal Docker network (`socketai_net`). To poke an internal service for debugging:

```bash
docker exec socketai_agent curl -s http://network_tools:8004/process/health
docker exec socketai_agent curl -s http://memory:8003/semantic/veer
docker exec socketai_agent curl -s http://chat:8002/sessions?user_id=veer
```

### Environment variables (`.env`)

```bash
# === LLM ===
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxx
SUPERVISOR_MODEL=llama-3.1-8b-instant
WORKER_MODEL=llama-3.3-70b-versatile
EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2

# === Service URLs (used inside docker network) ===
GATEWAY_URL=http://gateway:8000
AGENT_URL=http://agent:8001
CHAT_URL=http://chat:8002
MEMORY_URL=http://memory:8003
NETWORK_TOOLS_URL=http://network_tools:8004

# === MongoDB ===
MONGO_URI=mongodb://mongo:27017
MONGO_DB=socketai

# === Memory storage paths inside containers ===
CHROMA_PATH=/data/chroma
SQLITE_PATH=/data/sqlite/semantic.db
PROCEDURAL_PATH=/data/procedural/habits.json

# === Memory tuning ===
WORKING_WINDOW=8
EPISODIC_TOP_K=4
MAX_CONTEXT_TOKENS=6000

# === Identity ===
ALLOWED_USER=veer
```

---

## HTTP API endpoints

### Gateway service — port 8000 (the only externally exposed API)

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/health` | — | `{"status":"ok"}` |
| POST | `/api/chat` | `{session_id?, user_id, message, face_verified}` | `{session_id, reply, route, tool_calls, usage}` |
| GET | `/api/sessions?user_id=<id>` | — | Array of sessions |
| GET | `/api/sessions/{session_id}` | — | `{session, messages[]}` |
| DELETE | `/api/sessions/{session_id}` | — | `{deleted: true}` |

### Agent service — internal port 8001

| Method | Path | Returns |
|---|---|---|
| POST | `/invoke` | Runs the full LangGraph; same response shape as `/api/chat` |
| GET | `/health` | `{"status":"ok"}` |

### Chat service — internal port 8002

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/sessions` | `{user_id, title?}` | new session doc |
| GET | `/sessions?user_id=<id>` | — | array of sessions |
| GET | `/sessions/{session_id}` | — | `{session, messages[]}` |
| DELETE | `/sessions/{session_id}` | — | `{deleted: true}` |
| POST | `/messages` | `{session_id, user_id, role, content, metadata?}` | `{saved: true}` |
| GET | `/messages/{session_id}?limit=<n>` | — | array of last N messages |
| GET | `/health` | — | `{"status":"ok"}` |

### Memory service — internal port 8003

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/episodic/add` | `{user_id, session_id, text, role}` | `{id}` |
| POST | `/episodic/recall` | `{user_id, query, top_k, exclude_session?}` | `{results[]}` |
| GET | `/semantic/{user_id}` | — | `{facts[], text}` |
| POST | `/semantic/extract` | `{user_id, session_id, user_message}` | `{extracted, facts[]}` |
| POST | `/procedural/record` | `{tool, success, error?, args_signature?}` | `{ok}` |
| GET | `/procedural` | — | `{habits, text}` |
| GET | `/health` | — | `{"status":"ok"}` |

### Network tools service — internal port 8004

| Method | Path | What |
|---|---|---|
| **Connectivity** | | |
| POST | `/conn/ping` | ping_host |
| POST | `/conn/traceroute` | traceroute_host |
| POST | `/conn/mtu` | mtu_discover |
| POST | `/conn/dualstack` | dual_stack |
| POST | `/conn/tcp` | tcp_connect |
| **Path** | | |
| POST | `/path/asn` | asn_lookup |
| POST | `/path/geo` | ip_geo |
| POST | `/path/reverse_dns` | reverse_dns |
| POST | `/path/mtr` | mtr_continuous |
| POST | `/path/anycast` | anycast_detect |
| **DNS** | | |
| POST | `/dns/audit` | dns_audit |
| POST | `/dns/propagation` | dns_propagation |
| POST | `/dns/dnssec` | dnssec_validate |
| POST | `/dns/email_auth` | email_auth |
| **TLS** | | |
| POST | `/tls/inspect` | tls_inspect |
| POST | `/tls/vuln` | tls_vuln_check |
| POST | `/tls/ct_logs` | ct_log_search |
| **Recon** | | |
| POST | `/recon/scan` | port_scan (nmap) |
| POST | `/recon/sweep` | quick_port_sweep |
| POST | `/recon/banner` | banner_grab |
| POST | `/recon/fingerprint` | fingerprint_stack |
| POST | `/recon/waf` | waf_detect |
| POST | `/recon/subdomains` | subdomain_enum |
| **HTTP / API** | | |
| POST | `/http/request` | http_request |
| POST | `/http/fuzz` | http_fuzz |
| POST | `/http/ratelimit` | rate_limit_probe |
| POST | `/http/security_headers` | security_headers_audit |
| POST | `/http/cors` | cors_test |
| POST | `/http/jwt` | jwt_inspect |
| POST | `/http/jwt_brute` | jwt_brute_hs256 |
| **Performance** | | |
| POST | `/perf/timing` | http_timing_breakdown |
| POST | `/perf/bandwidth` | bandwidth_estimate |
| POST | `/perf/jitter` | jitter_measure |
| POST | `/perf/forecast` | bandwidth_forecast |
| **Packet** | | |
| POST | `/packet/capture` | packet_capture |
| POST | `/packet/retrans` | retrans_analyze |
| **Local system** | | |
| GET | `/process/list` | list_processes |
| GET | `/process/health` | system_health |
| GET | `/system/routes` | routing_table |
| GET | `/system/arp` | arp_table |
| GET | `/system/listening` | listening_sockets |
| GET | `/system/firewall` | firewall_rules |
| GET | `/system/interfaces` | interface_stats |
| GET | `/system/wifi` | wifi_scan |
| **Command & topology** | | |
| POST | `/command/run` | run_command (whitelisted) |
| POST | `/topology/analyze` | networkx graph metrics |
| POST | `/api/collection` | run an API test collection |
| GET | `/health` | `{"status":"ok"}` |

---

## Configuration

### CLI configuration

The CLI stores its config in OS-specific user directories (via `platformdirs`):
- **Linux**: `~/.config/socketai/config.json`
- **macOS**: `~/Library/Application Support/socketai/config.json`
- **Windows**: `%APPDATA%\socketai\config.json`

Inspect with `socketai config --show`. Edit any field with `socketai config --<key> <value>`.

### Last-session memory

Your last session ID is saved to `~/.local/share/socketai/last_session` (or platform equivalent). When you type `socketai` with no flags, it auto-resumes that session.

---

## Test queries

### Smoke test (paste these one at a time after `socketai`)

```
hi, what can you do?                                              → general_chat, no tools
ping 1.1.1.1 5 times                                              → network_diagnostic, ping_host
trace the route to github.com                                     → network_diagnostic, traceroute_host
investigate flaky connection to api.github.com, run mtr 10 cycles → network_diagnostic, mtr_continuous (+ asn_lookup, ip_geo)
what's the ASN and owner of 8.8.8.8?                              → network_diagnostic, asn_lookup
test ipv4 and ipv6 reachability for cloudflare.com                → network_diagnostic, dual_stack
what's listening on this machine?                                 → network_diagnostic, listening_sockets
show me the routing table                                         → network_diagnostic, routing_table
show all DNS records for github.com                               → dns_tls, dns_audit
audit SPF, DKIM, DMARC for gmail.com                              → dns_tls, email_auth
inspect the TLS cert for api.github.com                           → dns_tls, tls_inspect
probe weak TLS support on github.com                              → dns_tls, tls_vuln_check
scan ports 1-1024 on scanme.nmap.org                              → recon, port_scan
enumerate subdomains of github.com                                → recon, subdomain_enum
fingerprint the tech stack of github.com                          → recon, fingerprint_stack
is there a WAF in front of cloudflare.com?                        → recon, waf_detect
do a GET request to https://api.github.com/zen                    → api_security, http_request
audit security headers on https://github.com                      → api_security, security_headers_audit
break down the timing for https://github.com                      → performance, http_timing_breakdown
measure jitter to 1.1.1.1 over 30 samples                         → performance, jitter_measure
run "dig +short example.com MX"                                   → command_executor, run_command
```

### Memory test

```
1. socketai --new
   you ▸ my home network is 10.0.0.0/24 and I run Linux
   you ▸ :q
2. socketai --new
   you ▸ what's my home network and OS?
   → assistant recalls "10.0.0.0/24" and "Linux" from semantic memory
```

### Resume test

```
1. socketai sessions             # see numbered list
2. socketai resume <id>          # CLI replays last 10 messages, you continue
3. you ▸ continue from where we left off
   → conversation context preserved server-side automatically
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `socketai: command not found` after install | PATH not refreshed | Open a new terminal |
| `gateway not reachable` on launch | Stack not started | `socketai start`, wait ~30s |
| 500 errors on every query | Bad Groq key | Check `.env`, then `docker compose up -d --build agent` |
| 500 then "Application startup complete" | Transient connection flap on first request | Patched (httpx retries=3); just retry the query |
| `nmap: timeout` | Outbound scanning blocked by ISP | Try `quick_port_sweep`, or scan from a different network |
| `path_mtu: null` | DF probes blocked along path | Normal on some networks |
| `ipv6_reachable: false` | Docker Desktop disables v6 by default | Container limitation, not your network |
| Wifi scan returns "no wireless interface" | Container has no radio | Expected — needs host_agent (out of scope v1) |
| Packet capture mostly empty | Container interface idle | Trigger traffic in another window while capturing |
| Random 429 on Groq | Free-tier rate limit | Wait 30s, retry |
| PowerShell breaking quotes in `chat` | Inner double quotes | Wrap whole arg in single quotes: `'POST {"a":"b"} ...'` |
| `port 8000 already in use` | Another app on 8000 | Edit compose: `"8010:8000"`, then `socketai config --gateway http://localhost:8010` |

### Useful debug commands

```bash
# Watch what the agent is doing in real time
socketai logs agent

# Watch tool service for tool call traces
socketai logs network_tools

# Watch memory writes
socketai logs memory

# Inspect semantic facts in SQLite
docker exec socketai_memory python -c "import sqlite3; c=sqlite3.connect('/data/sqlite/semantic.db'); print(c.execute('select * from facts').fetchall())"

# Inspect procedural habits JSON
docker exec socketai_memory cat /data/procedural/habits.json

# Inspect recent sessions in Mongo
docker exec socketai_mongo mongosh socketai --eval "db.sessions.find().sort({updated_at:-1}).limit(5).toArray()"

# Reset everything (data wiped):
docker compose down -v
rm -rf data/
socketai start
```

---

## License

Personal project. All third-party tools (nmap, scapy, dnspython, etc.) retain their original licenses.

## Acknowledgments

- LangGraph + LangChain for the agent runtime
- Groq for fast LLM inference
- ChromaDB for episodic memory
- The python-nmap, scapy, dnspython, cryptography, psutil ecosystems