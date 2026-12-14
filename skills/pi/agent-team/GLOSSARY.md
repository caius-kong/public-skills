# Agent-team

Delegated engineering work and patrol of agent sessions the operator started by hand.

## Language

中文文档使用这些词的中文渲染：**巡逻控制器**（Controller）/ **巡逻者**（Adopter）/ **接管**（Takeover）/ **接管记录** / **接管报告** / **孤立 agent**（Orphan）/ **所有权标记** / **台账**（Ledger）/ **监督**（Supervision）/ **监督者**（Supervisor）/ **工程师**（Engineer）/ **收尾汇报**（Closing report）。

These definitions stay harness-neutral on purpose: tool names and commands belong in the requirements' harness mapping, not here.

### Delegation

**Supervisor** (监督者):
The operator's delegate who interprets the assignment, dispatches and supervises one or more **Engineers**, and accepts their results without doing their work.
_Avoid_: Manager, coordinator

**Engineer** (工程师):
An agent responsible for executing the work assigned by a **Supervisor**.
_Avoid_: Worker

**Closing report** (收尾汇报):
The **Supervisor**'s brief account to the operator of each **Engineer's** outcome, distinct from the engineer's full result.
_Avoid_: Digest

### Patrol

**Controller**:
The process that finds **orphan** agents and starts or reuses a paired **adopter**. It does not answer the target agent itself.
_Avoid_: Patroller, patrol mode, dispatcher

**Orphan**:
A live agent that no controller has claimed. The current harness marks ownership on the agent; an agent without that mark is an orphan.
_Avoid_: unmanaged agent, stray agent, isolated agent

**Adopter**:
An agent paired one-to-one with a target discovered by the **Controller**, supervising it during a **takeover** and available for later takeovers of that same target.
_Avoid_: Patroller, supervisor, manager, bot

**Pairing**:
The association between a target and its **adopter** that persists between **takeovers**. A replacement may be paired after the earlier adopter is confirmed absent and its unresolved work is addressed.
_Avoid_: Session, takeover

**Takeover**:
One period during which an **adopter** supervises its target. A target has at most one takeover at a time.
_Avoid_: Session, attachment, adoption, management

**Takeover record**:
A **ledger** record of one **takeover**, including whether it is active or has ended. Ending it does not close the **adopter** or the target.
_Avoid_: Lease, lock, mutex, claim

**wait reply**:
The condition on an agent's last message that decides whether its supervisor still owes it a reply: a question addressed to the supervisor, a delivery awaiting acceptance, or a decision requested. A permission dialog is not one. Idle alone is not one — a settled turn that asks for nothing ends supervision.
_Avoid_: blocked, idle, needs input, stalled

**Supervision**:
One supervisor's continuous responsibility over one assignment, from the brief it sends until a real ending: the operator speaks in the engineer's own session, the engineer's session closes, the engineer's last message is not a **wait reply**, or the operator asked at dispatch for no supervision. Idle is never an ending.
_Avoid_: watch, monitoring, session

**Ledger**:
The durable record of **takeovers**, answers, and their outcomes.
_Avoid_: Log, state file, database

**Takeover report**:
The human-readable account of a **takeover**: what was answered, under what authority, what remains for the operator, and where the evidence is.
_Avoid_: Log, summary, handoff

**Ownership mark**:
What the current harness lets a controller set on an agent to claim it. Its absence is what makes an agent an **orphan**, and it is how a **controller** keeps its own adopters out of the candidate set.
_Avoid_: Controller name (that is the Herdr rendering), label, tag, alias
