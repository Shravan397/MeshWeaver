\# MeshWeaver Operations Guide



\## 1. Purpose



This guide explains how to configure, start, monitor, test, and troubleshoot a MeshWeaver node.



MeshWeaver is a Python-based peer-to-peer distributed task broker prototype. Nodes communicate over UDP, discover peers, exchange heartbeat messages, monitor resource usage, and coordinate task execution.



This guide describes the current implementation. It does not claim production readiness.



\## 2. Requirements



\- Python 3.10 or newer

\- Git

\- pip

\- Windows, Linux, or macOS

\- A terminal with access to the project directory



The core project is designed to avoid mandatory third-party runtime dependencies. Development and optional demonstration features may require additional packages.



\## 3. Environment Setup



Clone the repository and enter its directory:



```bash

git clone https://github.com/Shravan397/MeshWeaver.git

cd MeshWeaver

```



Create a virtual environment:



```bash

python -m venv .venv

```



Activate it on Windows Command Prompt:



```bat

.venv\\Scripts\\activate

```



Activate it on Windows PowerShell:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Install development dependencies:



```bash

python -m pip install --upgrade pip

pip install -e ".\[dev]"

```



\## 4. Starting a MeshWeaver Node



Every node requires a listening host and UDP port.



Start the first node:



```bash

python -m meshweaver --host 127.0.0.1 --port 9000

```



Start a second node in another terminal:



```bash

python -m meshweaver --host 127.0.0.1 --port 9001 --peer-host 127.0.0.1 --peer-port 9000 --ping

```



The second node sends an initial PING to the first node.



Use different ports for nodes running on the same computer. Stop a node with `Ctrl+C`.



\## 5. Peer Discovery



MeshWeaver uses the peer discovery component to identify other nodes.



The discovery process:



1\. A node sends a PING message to a known peer.

2\. The receiving node identifies the sender.

3\. The receiver responds with a PONG message.

4\. Peer information is registered or updated in the local registry.

5\. The registry stores the peer's node ID, address, status, and last-seen timestamp.



Peer records are maintained locally in memory.



\## 6. Heartbeat Monitoring



The HeartbeatManager periodically checks whether known peers are responsive.



Default configuration:



| Setting | Default |

|---|---:|

| Heartbeat interval | 5 seconds |

| Heartbeat timeout | 15 seconds |



A heartbeat cycle sends PING messages and waits for matching PONG responses.



When a peer does not respond within the configured timeout, it can be marked INACTIVE.



Heartbeat monitoring runs separately from the main asyncio event loop. A thread-safe transport adapter schedules UDP sends on the event loop.



\## 7. CPU and RAM Monitoring



MeshWeaver collects local resource information through its resource monitoring component.



The runtime tracks:



\- CPU utilization percentage

\- RAM utilization percentage

\- Total RAM

\- Available RAM

\- Resource measurement timestamp



Resource information is shared with active peers through RESOURCE\_UPDATE messages.



The scheduler can use peer resource information when selecting a worker for a task.



\## 8. Task Execution Lifecycle



The task subsystem contains the task model, queue, scheduler, and executor.



A typical task lifecycle is:



1\. A task is submitted with a task type and payload.

2\. The task is added to the local asynchronous queue.

3\. The scheduler selects an eligible active peer.

4\. The executor sends a TASK\_ASSIGN message.

5\. The receiving worker executes the registered handler.

6\. The worker sends a TASK\_RESULT message.

7\. The coordinator updates the task status and stores the result.



Supported built-in task handlers include:



\- `echo` — returns the supplied payload.

\- `sum` — calculates the sum of a list of numbers.

\- `sha256` — calculates a SHA-256 digest for supplied text.



Task statuses are:



| Status | Meaning |

|---|---|

| PENDING | Waiting in the

