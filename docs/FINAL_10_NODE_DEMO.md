# Final 10-Node Demonstration

Use the current [Demonstration Guide](../DEMO_GUIDE.md) for the tested browser
workflow and exact commands. This file supersedes an earlier demonstration
checklist that described terminal-dashboard and live-failure observations not
covered by the final acceptance run.

The latest December 18, 2026 verification started ten independent node
processes and passed peer discovery, resource gossip, remote task execution,
weighted scheduling, worker reassignment, bootstrap-loss survival, dashboard
submissions, and WebSocket task completion. See the [Markdown report](../reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.md),
[JSON evidence](../reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.json),
and [Final Acceptance Report](../FINAL_ACCEPTANCE_REPORT.md).

Interactive terminal-dashboard refresh remains **NOT TESTED**. Running-task
remote cancellation is unsupported, and capacity rejections are not
automatically retried.
