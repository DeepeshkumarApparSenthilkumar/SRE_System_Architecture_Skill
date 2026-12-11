# Architecture & Flow Diagram Guide (Mermaid)

Every full architecture review includes a concise Mermaid diagram derived strictly from verified components and flows in the System Map. Never invent components or queues that were not observed in code.

## C4 Container / Component Flowchart Template

```mermaid
flowchart LR
  Client["Client / Caller"] -->|HTTP / gRPC| API["API Gateway / Entry (`src/api/`)"]
  API -->|Reads / Writes| DB[("Primary DB")]
  API -->|Enqueues| Queue[["Job Queue"]]
  Queue --> Worker["Background Worker (`src/worker/`)"]
  Worker -->|Calls| Ext["External API (timeout: yes/no)"]
```

## Critical Flow Sequence Diagram (Optional for Complex Async/Distributed Paths)

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API Handler
  participant D as Database
  participant W as Worker
  C->>A: POST /orders
  A->>D: INSERT order (PENDING)
  A-->>C: 202 Accepted
  Note over A,W: Boundary: crash after DB commit before enqueue
  W->>D: Poll PENDING orders
```

## Rules
- Quote labels containing parentheses, slashes, or colons: `id["API (`src/api.py`)"]`.
- Annotate external calls with `[timeout: yes/no]` or `[retry: yes/no]` observed in code.
- Keep diagrams under 25 nodes so they remain readable in Markdown, GitHub, and offline HTML.
