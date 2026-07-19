# devops-bash-agent

[![CI](https://github.com/vinay-madan/devops-bash-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/vinay-madan/devops-bash-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

An AI agent that diagnoses real infrastructure problems by **running commands** — not by guessing. It inspects services, reads logs, checks Kubernetes, cross-references metrics, and reports a root cause with a fix.

Built with **Claude** (the brain), **LangChain / LangGraph** (the ReAct loop), and plain **Python functions** (the tools).

```text
You:   The API is responding slowly. Find out why.
Agent: -> get_system_overview()          CPU 87%, memory 94%
       -> get_top_processes(memory)      two api workers at 88% RAM
       -> read_service_logs(api-worker)  slow queries, pool exhausted
       -> check_service_status(postgresql)  checkpoints > 30s
       Root cause: database bottleneck, not the app. Here's the fix...
```

## Features

- **Read-only by design** — a code-level safety layer blocks destructive commands (`rm -rf`, `dd`, pipe-to-shell, etc.); the LLM cannot bypass it
- **System diagnostics** — CPU/memory/disk snapshots, service status, ports, top processes
- **Log analysis** — journald logs, file reads, pattern search with context
- **Kubernetes** — pods, events, logs, resource usage (read verbs only)
- **Multi-turn memory** — follow-up questions keep full context
- **Streaming** — watch every tool call as the agent reasons
- **REST API** — optional FastAPI wrapper for CI/CD and monitoring hooks

## Architecture

```text
┌──────────────────────────────────────────────────────────────────────┐
│                       devops-bash-agent Pipeline                     │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   main.py (CLI)          POST /query                                 │
│   interactive │ one-shot   (api.py · FastAPI)                        │
│        │                        │                                    │
│        └────────┬───────────────┘                                    │
│                 ▼                                                    │
│        ┌─────────────────────────┐                                   │
│        │       agent/core.py     │                                   │
│        │  Claude + ReAct loop    │◄──── MemorySaver                  │
│        │      (LangGraph)        │      (multi-turn context)         │
│        └───────────┬─────────────┘                                   │
│                    │  think → act → observe → repeat                 │
│                    ▼                                                 │
│        ┌─────────────────────────┐                                   │
│        │     agent/safety.py     │                                   │
│        │     (Decision Gate)     │                                   │
│        └───────────┬─────────────┘                                   │
│                    │                                                 │
│      ┌─────────────┼─────────────────┐                               │
│      ▼             ▼                 ▼                               │
│   SAFE          SENSITIVE         BLOCKED                            │
│   (execute)     (execute + log)   (flow stops ⛔)                    │
│      │             │                                                 │
│      └──────┬──────┘                                                 │
│             ▼                                                        │
│   ┌───────────────────────────────────────────────┐                  │
│   │               agent/tools/                    │                  │
│   │  bash.py     system.py      kubernetes.py     │                  │
│   │  commands    CPU/mem/disk   pods · events     │                  │
│   │  files/logs  ports/procs    logs (read-only)  │                  │
│   └───────────────────────┬───────────────────────┘                  │
│                           │  output truncated, fed back to loop      │
│                           ▼                                          │
│              ✅ FINAL ANSWER: root cause                             │
│                 + evidence + recommended fix                         │
│                                                                      │
│   GET /status/{job_id} ◄── poll async result (API mode)              │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

Every command the agent proposes passes through the decision gate in `agent/safety.py` **before** execution — safe commands run silently, sensitive ones run with an audit log entry, and destructive ones are hard-blocked in code. The ReAct loop keeps iterating (think → act → observe) until the agent can name a root cause with evidence.

## Quickstart

```bash
git clone https://github.com/vinay-madan/devops-bash-agent && cd devops-bash-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # add your ANTHROPIC_API_KEY

python main.py              # interactive mode
python main.py "Is the database service healthy?"   # one-shot mode
```

## Project structure

```text
devops-bash-agent/
├── agent/
│   ├── core.py              # agent assembly (Claude + tools + ReAct loop)
│   ├── safety.py            # command allow/deny layer
│   └── tools/
│       ├── bash.py          # run_command, read_file, logs, grep
│       ├── system.py        # overview, services, ports, disk
│       └── kubernetes.py    # read-only kubectl wrappers
├── main.py                  # CLI (interactive + one-shot)
├── api.py                   # optional FastAPI wrapper
├── config.py                # model, timeouts, limits
└── tests/test_safety.py
```

## Things to ask it

```text
"Nginx is returning 504 errors. Find the root cause."
"Which pods in production are close to their memory limits?"
"Check disk space and find what's eating it."
"Check auth logs for failed login attempts in the last hour."
```

## Docker

```bash
docker build -t devops-bash-agent .

# REST API on :8000
docker run -p 8000:8000 --env-file .env devops-bash-agent

# Interactive CLI, with host logs mounted read-only
docker run -it --env-file .env -v /var/log:/var/log:ro devops-bash-agent python main.py
```

The image runs as a non-root user and only ships read-only diagnostic CLIs (plus `kubectl`). Mount whatever you want it to inspect with `:ro`.

## REST API

```bash
uvicorn api:app --port 8000

curl -X POST localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Run a health check on all services"}'
# -> {"job_id": "...", "status": "running"}

curl localhost:8000/query/<job_id>   # poll for the result
```

## Safety model

1. Every command passes through `agent/safety.py` **before** execution.
2. Destructive patterns are hard-blocked; sensitive ones (sudo, ssh, deletes) are logged; read-only ones pass silently.
3. kubectl is restricted to read verbs (`get`, `describe`, `logs`, `top`, ...).
4. Enforcement lives in code, not the prompt — prompt injection can't unlock it.

Run the checks locally: `ruff check . && pytest` — the same gate CI runs on every push.

> Even so: run this with a low-privilege user, and don't point it at production until you trust it on staging.

## Extending

Add a tool in three steps: write a function, decorate it with `@tool`, append it to the list in `agent/core.py`. Ideas: AWS CLI, Datadog, PagerDuty, GitHub API, Slack notifications, or gated write-actions with human approval.

## License

MIT
