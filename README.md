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

We continued testing and integrating the developed components
