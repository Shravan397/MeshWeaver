# MESHWEAVER
## WEEK 1 & WEEK 2 INTERNSHIP PROGRESS REPORT

**Organization:** Infotact Solutions  
**Internship Domain:** Python Development  
**Project Title:** MeshWeaver – Zero-Dependency P2P Async Task Broker  
**Project Category:** Distributed Systems and Edge Computing  
**Team Leader:** Shravan Varankar  
**Team Members:** Shravan, Lakshmi, Sanga, Ganesh and Ajay  
**Project Duration:** 10 November – 10 December 2026

---

# 1. PROJECT INTRODUCTION

## 1.1 About the Project

MeshWeaver is a peer-to-peer asynchronous task broker designed to allow multiple independent nodes to communicate and distribute tasks without depending on a centralized broker.

Traditional task-processing systems commonly use external services such as Redis or RabbitMQ. These services require additional infrastructure and may become a single point of failure.

Our objective is to develop a decentralized system where nodes can discover each other, exchange messages, monitor available resources and distribute tasks across the network.

## 1.2 Project Objectives

1. Develop a peer-to-peer network using Python.
2. Enable communication between independent nodes.
3. Implement peer discovery and peer registration.
4. Monitor CPU and RAM resource information.
5. Develop an asynchronous task queue and execution system.
6. Implement CPU-aware task scheduling.
7. Detect inactive peers and support task recovery.
8. Explore decentralized discovery through Kademlia DHT.

# 2. WEEK 1 – FOUNDATION AND INITIAL NETWORK DEVELOPMENT

## 2.1 Weekly Objective

The main objective of Week 1 was to establish the foundation of MeshWeaver by developing node identity, basic network communication, message handling and initial peer-management components.

## 2.2 Work Completed

### A. Node Implementation

We developed the initial node structure.

Each node represents an independent participant in the network.

The node implementation includes:
- Unique node identification using UUID.
- Hostname information.
- Node status.
- Basic node information in JSON format.

**Purpose:** To ensure that every participating node can be uniquely identified.

### B. Asynchronous Network Communication

We started implementing network communication using Python's `asyncio` and UDP.

UDP allows nodes to exchange lightweight messages without establishing a connection for every communication.

**Purpose:** To establish communication between independent MeshWeaver nodes.

### C. Message Protocol Using JSON

We developed a structured message protocol using JSON.

The protocol includes:
- Sender and receiver identification.
- Message type.
- Timestamp information.
- Protocol versioning.
- Message validation.
- Basic error and size handling.

**Purpose:** To ensure that nodes exchange messages in a consistent and understandable format.

### D. PING/PONG Communication

We implemented the initial PING/PONG communication mechanism.

- PING: A node sends a message to check another node.
- PONG: The receiving node responds to confirm communication.

**Purpose:** To verify basic communication between network participants.

### E. Peer Registry

We developed the peer registry to maintain information about discovered nodes.

It maintains:
- Peer ID.
- Host address.
- Port number.
- Peer status.
- Last-seen information.

**Purpose:** To maintain a local record of known peers.

### F. Initial CPU-Aware Scheduling Foundation

We started developing the scheduling foundation to consider CPU availability when selecting a node for task execution.

**Purpose:** To move towards distributing tasks according to available computing resources.

### G. Initial Testing

We performed initial tests to verify the basic project components.

The Week 1 progress included **19 passing tests** at that stage.

## 2.3 Technologies Used

| Technology | Application |
|---|---|
| Python | Core development |
| asyncio | Asynchronous programming |
| UDP | Network communication |
| JSON | Message serialization and exchange |
| UUID | Unique node identification |
| Git and GitHub | Version control and collaboration |
| pytest | Automated testing |

## 2.4 Week 1 Deliverables

- Initial MeshWeaver project structure.
- Node identity and basic node implementation.
- UDP communication foundation.
- JSON-based message protocol.
- Initial PING/PONG communication.
- Peer registry foundation.
- Initial CPU-aware scheduling work.
- 19 passing tests.

## 2.5 Week 1 Outcome

By the end of Week 1, we had established the basic networking foundation of MeshWeaver. Nodes could be represented independently, exchange structured messages and maintain information about known peers.

---

# 3. WEEK 2 – PEER DISCOVERY, RESOURCE MONITORING AND TASK PROCESSING

## 3.1 Weekly Objective

The main objective of Week 2 was to extend the networking foundation and develop the components required for peer discovery, node health monitoring, resource updates and asynchronous task processing.

## 3.2 Work Completed

### A. Peer Discovery

We extended the peer-management functionality to support discovering and registering other nodes through network communication and bootstrap information.

The discovery component:
- Receives peer messages.
- Validates incoming messages.
- Checks the sender's network address.
- Registers new peers.
- Updates existing peer information.

**Purpose:** To allow nodes to identify and maintain information about other participants in the network.

### B. Heartbeat Mechanism

We worked on heartbeat-based monitoring to check whether discovered peers remain active.

The mechanism includes:
- Periodic heartbeat communication.
- PING/PONG responses.
- Response-time monitoring.
- Detection of inactive peers.

**Purpose:** To identify nodes that are no longer responding.

### C. CPU and RAM Resource Monitoring

We developed resource-monitoring functionality to collect CPU and RAM information.

Nodes exchange resource information periodically, with a target update interval of five seconds.

**Purpose:** To provide the scheduler with resource information that can help it make better task-allocation decisions.

### D. Asynchronous Task Queue

We developed the foundation of the asynchronous task queue and task lifecycle management.

The task-processing workflow includes:
1. Task submission.
2. Task registration in the queue.
3. Pending task management.
4. Task assignment.
5. Execution tracking.
6. Result handling.

**Purpose:** To manage submitted tasks without blocking the main network communication process.

### E. CPU-Aware Task Scheduling

We extended scheduling functionality to consider peer resource information.

The scheduler evaluates available peer information and prioritizes eligible nodes with lower CPU usage.

**Purpose:** To distribute tasks more efficiently across participating nodes.

### F. Remote Task Execution and Result Handling

We worked on connecting task submission, scheduling and execution.

The system was extended to support:
- Sending task assignments to selected peers.
- Executing supported task handlers.
- Returning task results.
- Tracking task execution status.

**Purpose:** To enable tasks to be processed by a peer instead of only on the submitting node.

### G. Automated Testing and Integration

We continued testing and integrating the developed components.

Testing focused on:
- Peer discovery and registry operations.
- Message validation.
- Heartbeat behaviour.
- Resource monitoring.
- Task queue operations.
- Scheduling logic.
- Task execution and result handling.

The project also used GitHub collaboration and automated checks to support code integration and quality.

## 3.3 Technologies Used

| Technology | Application |
|---|---|
| Python | Core implementation |
| asyncio | Concurrent asynchronous operations |
| UDP | Peer messaging |
| JSON | Network message format |
| Heartbeat | Peer availability monitoring |
| CPU/RAM monitoring | Resource information |
| Task Queue | Task lifecycle management |
| Git and GitHub | Team collaboration |
| pytest | Automated testing |
| Ruff | Code quality checks |

## 3.4 Week 2 Deliverables

- Extended peer discovery and registration.
- Heartbeat-based peer monitoring.
- Peer response-time tracking.
- Inactive peer detection.
- CPU and RAM monitoring foundation.
- Periodic resource-update functionality.
- Asynchronous task queue.
- CPU-aware scheduling.
- Remote task execution and result handling.
- Continued automated testing and integration.

## 3.5 Week 2 Outcome

By the end of Week 2, MeshWeaver had progressed beyond basic node communication. We had developed important components for discovering peers, monitoring their availability, sharing resource information and managing distributed task execution.

---

# 4. TEAM COLLABORATION AND RESPONSIBILITIES

The project was developed collaboratively using Git and GitHub.

Each team member contributed to a separate part of the system.

| Team Member | Main Area of Contribution |
|---|---|
| Shravan | Peer discovery, runtime integration, task execution and recovery |
| Ganesh | UDP networking, heartbeat and peer recovery |
| Sanga | Peer registry and concurrency-related testing |
| Ajay | CPU/RAM monitoring and resource-aware scheduling |
| Lakshmi | Task model, queue and validation |

The team followed a branch-based development workflow. Changes were developed separately, reviewed through pull requests and integrated into the main project.

---

# 5. CHALLENGES FACED

During the first two weeks, we worked through several development challenges:

1. **Asynchronous communication:** Understanding how multiple nodes communicate without blocking one another.
2. **Peer management:** Maintaining correct information about discovered peers.
3. **Message validation:** Handling invalid or incomplete network messages.
4. **Node availability:** Identifying peers that stop responding.
5. **Resource-based scheduling:** Using CPU and RAM information when selecting a worker.
6. **Integration:** Connecting independently developed modules while maintaining code quality.

These challenges helped us understand practical concepts in distributed systems and asynchronous Python development.

---

# 6. CURRENT PROGRESS AND REMAINING DEVELOPMENT

At the end of Week 2, the core networking and task-processing foundation was in place, but several advanced objectives still required further development and validation.

| Component | Progress |
|---|---|
| Node identity | Implemented |
| UDP communication | Implemented |
| JSON message protocol | Implemented |
| PING/PONG | Implemented |
| Peer registry and discovery | Implemented |
| Heartbeat monitoring | Implemented |
| CPU/RAM monitoring | Foundation implemented |
| Asynchronous task queue | Implemented |
| CPU-aware scheduling | Implemented |
| Remote task execution | Foundation implemented |
| Kademlia DHT | Further development required |
| Complete resource gossip validation | Further development required |
| Cloudpickle-based arbitrary callable execution | Further development required |
| Ten-node network audit | Further validation required |
| Security using TLS and signatures | Planned future work |

*Note: This table represents the Week 1–2 development stage, not the final project status.*

### Security note: Serialized task execution

MeshWeaver uses `cloudpickle` to deserialize and execute serialized Python callables. Deserialization of untrusted data can execute arbitrary code. Therefore, serialized task execution must only be enabled between trusted peers. SHA-256 payload and result hash checks help detect data corruption or modification, but do not authenticate the sender or establish peer trust. TLS and message signatures remain planned security improvements.

---

# 7. CONCLUSION

During the first two weeks of the internship project, we successfully established the core foundation of MeshWeaver.

Week 1 focused on node implementation, asynchronous networking, structured communication and initial peer management.

Week 2 focused on extending the system with peer discovery, heartbeat monitoring, resource monitoring, asynchronous task management and CPU-aware scheduling.

This work provided the foundation for the next development stages, which focus on improving decentralization, fault tolerance, distributed execution, serialization and network reliability.

**Overall, Week 1 and Week 2 transformed MeshWeaver from an initial project structure into a working foundation for a peer-to-peer asynchronous task broker.**
