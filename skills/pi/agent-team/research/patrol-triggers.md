# Research: silence as a trigger, and detecting "the human is typing"

Labels: **[D]** direct evidence (source states it) · **[I]** researcher inference (my reasoning over evidence) · **[U]** unverified / could not confirm.
Scope: primary sources only — RFCs, vendor reference docs, kernel/API headers, vendor postmortems, bug trackers, papers. No design proposal.

## Summary

"Silent for N minutes" is a **wall-clock lease expiry**, not a measurement of the other party's state — every system that relies on it documents the same two failure modes: acting on a healthy-but-quiet party, and failing to act on a busy-but-alive one. The one normative statement in the literature is blunt: RFC 9293 MUST-29 forbids treating a missed probe as a dead peer **[D]**. "The human is typing right now" is **not** observable at any layer I could verify: chat protocols carry a *client-declared, self-renewed lease* (Matrix is the explicit form), macOS exposes only "seconds since the last input event" and per-key down-state, and no OS or terminal API exposes another process's unsent composer text **[D for each API's shape; I for the absence claim]**.

---

# Part 1 — Silence / idle timeouts as triggers

## 1.1 systemd: `RuntimeMaxSec`, `TimeoutStartSec`, `WatchdogSec`

**What the docs say [D]** — `systemd.service(5)` (freedesktop, latest):
- `TimeoutStartSec=`: "Configures the time to wait for start-up. If a daemon service does not signal start-up completion within the configured time, the service will be considered failed and will be shut down again. The precise action depends on the `TimeoutStartFailureMode=` option." Disabled by default for `Type=oneshot`.
- `TimeoutStartFailureMode=` / `TimeoutStopFailureMode=`: `terminate` | `abort` | `kill`, default `terminate`. → the *response* to a timeout is itself configurable, and the gentle option is the default.
- `RuntimeMaxSec=`: "Configures a maximum time for the service to run. If this is used and the service has been active for longer than the specified time it is terminated and put into a failure state." Default `infinity`. No effect on `Type=oneshot`.
- `RuntimeMaxSec=` is **extensible at runtime**: if the service sends `EXTEND_TIMEOUT_USEC=…`, "this may cause the runtime to be extended beyond `RuntimeMaxSec=`". → the naive reading "exceeded runtime ⇒ hung" is explicitly wrong in the doc **[D]**.
- `RuntimeRandomizedExtraSec=` (v250) adds an evenly distributed jitter to `RuntimeMaxSec=`. → systemd ships a feature whose only purpose is to stop many units expiring simultaneously **[D]**; the reason (synchronised terminations) is **[I]**.
- `WatchdogSec=`: "The watchdog is activated when the start-up is completed. The service must call sd_notify(3) regularly with `WATCHDOG=1` (i.e. the "keep-alive ping"). If the time between two such calls is larger than the configured time, then the service is placed in a failed state and it will be terminated with `SIGABRT`."
- Restart-on-timeout is rate-limited: `systemd.unit(5)` — "Configure unit start rate limiting. Units which are started more than *burst* times within an *interval* time span are not permitted to start any more… particularly useful in conjunction with the service setting `Restart=`".

**What silence proves:** `RuntimeMaxSec=` proves **nothing about progress** — it is wall-clock only, so a slow-but-correct job and a hung job are indistinguishable **[I, from the doc's silence on progress]**. `TimeoutStartSec=` proves absence of a *readiness signal*, not absence of work **[I]**. `WatchdogSec=` proves the ping loop ran, not that the work was useful **[I]**.

**Documented failure mode:** the existence of `StartLimitIntervalSec=`/`StartLimitBurst=` is systemd's own acknowledgement that timeout-driven restarts loop **[D]**; the cascade is **[I]**.

## 1.2 Kubernetes liveness probes

**What the docs say [D]** — kubernetes.io probes concept page:
- `failureThreshold` default 3, `periodSeconds` default 10, `timeoutSeconds` default 1, `successThreshold` "Must be 1 for liveness and startup Probes."
- Probe result `Unknown`: "The diagnostic failed (no action should be taken, and the kubelet will make further checks)." → **a failed probe ≠ a failed target**, and the API models the difference.
- Caution block: "Liveness probes can be a powerful way to recover from application failures, but they should be used with caution… Incorrect implementation of liveness probes can lead to cascading failures. This results in restarting of container under high load; failed client requests as your application became less scalable; and increased workload on remaining pods due to some failed pods."
- Recommended mitigation: "A common pattern for liveness probes is to use the same low-cost HTTP endpoint as for readiness probes, but with a higher `failureThreshold`. This ensures that the pod is observed as not-ready for some period of time before it is hard killed." → **make silence first produce a reversible signal, then an irreversible one** **[D that this is the doc's recommendation]**.

**Sizing rule, from a different official page [D]** — `kube-controller-manager` flag reference, `--node-monitor-grace-period` (default 50s): "Amount of time which we allow running Node to be unresponsive before marking it unhealthy. **Must be N times more than kubelet's `nodeStatusUpdateFrequency`, where N means number of retries allowed for kubelet to post node status.**" This is the clearest published statement that a silence threshold is a function of (report period × retries), not a free parameter.

**Note on wording:** the K8s docs never say "false positive"; they say "incorrect implementation" **[D — absence of the phrase in the fetched page]**.

## 1.3 TCP keepalive and half-open connections

**The normative line [D]** — RFC 9293 §3.8.4 (STD 7, Aug 2022), MUST-29:
> "It is extremely important to remember that ACK segments that contain no data are not reliably transmitted by TCP. Consequently, if a keep-alive mechanism is implemented it MUST NOT interpret failure to respond to any specific probe as a dead connection."

Supporting requirements in the same section **[D]**: keepalives `MAY` be implemented; the application `MUST` be able to toggle per-connection (MUST-24); they `MUST` default to off (MUST-25); the idle interval `MUST` default to "no less than two hours" (MUST-28).

**RFC 1122 §4.2.3.6 [D]** gives the *reason* keepalive is not part of TCP: "because it could: (1) cause perfectly good connections to break during transient Internet failures; (2) consume unnecessary bandwidth…; and (3) cost money". And it scopes the mechanism: "A TCP keep-alive mechanism should only be invoked in server applications that might otherwise hang indefinitely and consume resources unnecessarily" — i.e. **keepalive is for reclaiming resources, not for establishing liveness truth [I, reading of the doc's own scoping]**.

**Half-open, defined [D]** — RFC 9293 §3.5.1: "An established connection is said to be 'half-open' if one of the TCP peers has closed or aborted the connection at its end without the knowledge of the other, or if the two ends of the connection have become desynchronized owing to a failure or reboot that resulted in loss of memory. Such connections will automatically become reset if an attempt is made to send data in either direction."
→ The documented cure for half-open is **send data**, not wait longer **[D]**. Silence is the *symptom* of the half-open state, and the only cheap detector is a probe that expects a *reply*, which is exactly what MUST-29 says you may not treat as definitive.

## 1.4 Hardware watchdog timers

**What the docs say [D]** — Linux kernel `Documentation/watchdog/watchdog-api.rst`:
- Basic mode: "the watchdog activates as soon as `/dev/watchdog` is opened and will reboot unless the watchdog is pinged within a certain time; this time is called the timeout or margin."
- The doc's own example of a *correct* daemon: "A more advanced driver could for example check that an HTTP server is still responding before doing the write call to ping the watchdog." → **a bare ping proves only that the pinging loop executed** **[D that this is the doc's framing; I for the generalisation]**.
- Documented failure mode of the daemon-crash kind: "When the device is closed, the watchdog is disabled… This is not always such a good idea, since if there is a bug in the watchdog daemon and it crashes the system will not reboot." Mitigation: `CONFIG_WATCHDOG_NOWAYOUT` — "there is no way of disabling the watchdog once it has been started."
- "Magic Close": the watchdog is only disabled if the char `'V'` was written just before close; otherwise "the driver will assume that the daemon (and userspace in general) died".
- Two-stage design is built in: `WDIOC_SETPRETIMEOUT` fires *before* the reset ("Note that the pretimeout is the number of seconds before the time when the timeout will go off") so that "Linux to record useful information (like panic information and kernel coredumps) before it resets".

**Asymmetry worth naming [I]:** a hardware watchdog is the *one* place where silence genuinely does mean failure, because the pinger is the workload itself and the cost of a false negative (a wedged box) dominates the cost of a false positive (a reboot). That asymmetry is the reason it is sound there and not elsewhere.

## 1.5 Dead-man's switches — the inverted case

**Healthchecks.io docs [D]**: "**Grace Time** is the additional time to wait before sending an alert when a check is late. Use this parameter to account for minor, expected deviations in job execution times." Also: "Whenever Healthchecks.io receives a 'start' signal, it expects a subsequent 'success' signal within Grace Time. If the success signal does not arrive within the configured Grace Time, Healthchecks.io will mark the check as failed and send out alerts."

**What this shows [I]:** even in the inverted case (silence = failure), the vendor's answer to false positives is *a grace window on top of a period*, i.e. the same two-parameter shape as systemd's `WatchdogSec` and K8s' `periodSeconds × failureThreshold`. The inversion changes the *meaning* of silence, not the *reliability* of it — a missed ping is still ambiguous (job late vs. job dead vs. network broken) **[I]**.

## 1.6 tmux `monitor-silence`

**What the docs say [D]** — `tmux(1)` (OpenBSD):
- "`monitor-silence [interval]` Monitor for silence (no activity) in the window within interval seconds. Windows that have been silent for the interval are highlighted in the status line. An interval of zero disables the monitoring."
- Companion options: `silence-action [any|none|current|other]`; `visual-silence [on|off|both]` — "If `monitor-silence` is enabled, prints a message after the interval has expired on a given window"; hook `alert-silence` — "Run when a window has been silent"; status symbol `~` — "The window has been silent for the `monitor-silence` interval".
- What "activity" means: the client notification `%output` is documented as "A window pane produced output."

**What silence proves [I, from the above]:** `monitor-silence` measures **output quiescence**, not input quiescence and not human quiescence. Consequences:
- A TUI that repaints a spinner or clock never goes silent → the trigger never fires while the agent is spinning **[I]**.
- A TUI that has drawn its prompt and is waiting emits nothing → the trigger fires immediately, regardless of whether a human is present **[I]**.
- Both are the same signal to tmux. This is the sharpest illustration of the general problem: **an idle timeout measures the producer, and you are trying to infer the consumer.**

## 1.7 CI idle timeouts

- **CircleCI [D]**: built-in "10 minute no-output timeout… if it has been 10 minutes since the last output, the build will be canceled and stopped." Vendor's own acknowledgement of the false positive: "This can cause users to encounter issues where they intend for a part of their build to continue beyond 10 minutes without giving output, but the system kills the process/job." Mitigation parameter: `no_output_timeout` — "Elapsed time the command can run without output. The default is 10 minutes."
- **GitHub Actions [D]**: limits page — "Job execution time | 6 hours | Each job in a workflow can run for up to 6 hours of execution time. If a job reaches this limit, the job is terminated and fails." That is wall-clock, not silence; no no-output timeout is documented on that page **[D — absence in fetched page]**.
- **GitLab [D]**: default maximum job time 60 minutes ("Jobs that run for more than 60 minutes time out"); "Pending jobs are dropped after 24 hours of inactivity."

**Reading [I]:** the two families differ in exactly the way the question cares about. CircleCI's silence trigger is the one that produces documented surprise; wall-clock limits produce predictable failures. Silence-based triggers are the ones that need the apology paragraph in the vendor docs.

## 1.8 Documented cases where an idle/silence timeout caused an unwanted action

1. **GitHub, Oct 2011 — heartbeat timeout ⇒ STONITH of a healthy host [D].** GitHub's own post: "we've had a few occurrences where load on our Xen servers spiked significantly, causing these heartbeat checks to time out repeatedly **even when the services they were checking were working correctly**." Sequence as published: heartbeat timeouts on `xen3` → Pacemaker tries to migrate the virtual server, the stop times out under load → "Pacemaker now determines that `xen3` is dead… The node is STONITH'd via an IPMI command that powers down the server" → "If the Xen server that was killed was running our load balancer at the time, HTTPS and Git traffic to GitHub stays down until it comes back up." (Date: page text says "early Saturday morning"; image paths carry `20111003` — treat the exact date as **[U]**.)
2. **corosync / RHEL 8 — premature failover from a 1s token timeout [D].** Red Hat Bugzilla 1870449, errata doc text: "Previously, the TOTEM token timeout value in the `corosync.conf` file was set to 1 second. This short timeout makes the cluster react quickly but in the case of network delays it **may result in premature failover**. The default value is now set to 3 seconds." Reporter's trigger: "whenever the network switchover and the cluster node with virtual I/O Shared Ethernet Adapter (SEA) getting fenced." Upstream maintainer's framing in comment 1: "Choosing right token timeout is always trade off between failover speed and ability to survive slower network/higher load." Note the QA data point: the "1 second" default was actually 1650 ms at runtime on a 3-node cluster because `token + (nodes-2)*token_coefficient` — i.e. the effective silence threshold was not the number in the config **[D]**.
3. **CloudNativePG #10423 — failover on a single 30s HTTP timeout during a VM pause [D].** "The operator decides to initiate failover based solely on its own HTTP health check to the pod IP (30s timeout in `rawInstanceStatusRequest`). It does not check whether the kubelet has also detected the failure… During a VM migration, the node is paused for a few seconds (typically 8-30s)… the operator's HTTP request times out and it initiates failover, even though the kubelet is also frozen and still considers the pod Ready. When the VM migration completes, the old primary comes back with PostgreSQL still running as primary." Proposed fix in the issue: require a second, independent signal (`IsPodReady`) before acting — "This naturally provides ~30s of protection."
4. **Kubernetes docs — restart cascades under load [D]**, quoted in §1.2.
5. **CircleCI — long silent builds killed [D]**, quoted in §1.7.
6. **RFC 1122's stated reasons for omitting keepalive [D]** — "cause perfectly good connections to break during transient Internet failures" — is a design-level record of this failure mode predating any of the above.

**Cross-case pattern [I]:** in cases 1–3 the harmful action was *irreversible* (power-off, fence, promote-new-primary) and the missing element was a **second independent signal** before committing. In case 3 the fix is literally "wait for the other observer to agree".

---

# Part 2 — Detecting that a human is currently typing / about to act

## 2.1 Chat typing indicators: Slack, Discord, Matrix

**Slack [D]** — `user_typing` event doc: summary "A channel member is typing a message"; payload fields are only `type`, `channel`, `user`; "Compatible APIs: `RTM`". RTM is legacy: "The RTM API isn't available for modern granular-permissions apps, and you can no longer create new legacy apps" (`docs.slack.dev/legacy/legacy-rtm-api`). A Slack maintainer confirms on the official SDK repo (bolt-js #885): "The `user_typing` event is a feature of the RTM API, but unfortunately it's not available in the Events API or Web API."
→ **No timestamp, no expiry, no "stopped typing" event.** A consumer must impose its own decay window **[I]**. Slack's modern surfaces instead expose a *declared* status (`assistant.threads.setStatus`), i.e. the app states what it is doing rather than the platform inferring it **[D that the method exists]**.

**Discord [D]** — Gateway events: "**Typing Start** — Sent when a user starts typing in a channel." Fields: `channel_id`, `guild_id?`, `member?`, `timestamp` ("Unix time (in seconds) of when the user started typing"), `user_id`. There is **no** typing-stop event in the receive-event list **[D — absence]**. How "stopped" is decided, from a maintainer answer in the official docs repo (discussion #3523): "Discord clients determine that typing has stopped somewhat heuristically. If a message is sent, or if there has been no activity for 5 to 10 seconds, typing is assumed to have stopped." **[D that this is the published answer; medium confidence as an authoritative statement — it is a community answer in the official docs repo, not spec text.]**
→ So Discord is *start-event + silence timeout for stop*. The stop half is the same construct as Part 1 **[I]**.

**Matrix [D]** — the cleanest documented model, and the one that generalises:
- Client → server: `PUT /rooms/{roomId}/typing/{userId}` with `{"typing": true, "timeout": 30000}`. Spec text: "This tells the server that the user is typing for the next N milliseconds where N is the value specified in the `timeout` key."
- Client behaviour (spec prose): "It is recommended that clients store a `boolean` indicating whether the user is typing or not. Whilst this value is `true` a timer should fire periodically every N seconds to send a typing HTTP request. **The value of N is recommended to be no more than 20-30 seconds.** This request should be re-sent by the client to continue informing the server the user is still typing… a safety margin of 5 seconds before the expected timeout runs out is recommended."
- Consumer side: "When a client receives an `m.typing` event, it MUST use the user ID list to **REPLACE** its knowledge of every user who is currently typing. The reason for this is that **the server does not remember** users who are not currently typing as that list gets big quickly."

**Conclusion for protocols [D/I]:** "user is typing" is **a renewable lease the sender grants**, not a state the receiver measures. Its expiry is the *designed* normal end state, and the spec itself budgets a 5s safety margin because renewal is expected to be late sometimes. A consumer that reads lease-expiry as "user stopped" is making an inference the protocol explicitly declines to make **[I]**.

## 2.2 macOS

**`CGEventSourceSecondsSinceLastEventType` — confirmed signature [D]** (header `CGEventSource.h`, and Apple's reference):
```c
CFTimeInterval CGEventSourceSecondsSinceLastEventType(CGEventSourceStateID stateID,
                                                      CGEventType eventType);
```
Swift: `class func secondsSinceLastEventType(_ stateID: CGEventSourceStateID, eventType: CGEventType) -> CFTimeInterval`. Available since 10.4 (Mac Catalyst 13.1+).

Header comment: "Return the elapsed time since the last event for a Quartz event source. To get the elapsed time since the previous input event --- keyboard, mouse, or tablet --- specify `kCGAnyInputEventType'."

**Event types covered [D]:** any `CGEventType` — the source state tables hold "modifier flag state, keyboard key state, mouse button state, and related internal parameters". Two documented coverage gaps that matter:
- Modifier keys do **not** generate `kCGEventKeyDown`: "Modifier keys produce `kCGEventFlagsChanged` events, not `kCGEventKeyDown` events, and do so both on press and release." A caller polling only `kCGEventKeyDown` under-counts typing **[D + I]**.
- Which events count depends on the state table: `kCGEventSourceStateCombinedSessionState` = "the combined state of all event sources posting to the current user login session" (includes programmatically posted events); `kCGEventSourceStateHIDSystemState` = "the combined state of all hardware event sources posting from the HID system" (the one the header says daemons should use). → the two tables answer different questions **[D]**.

**What it does *not* tell you [I, from the API shape]:** which application received the event, whether the app is a chat composer, or whether anything was typed into it. It is a global "time since last input" clock.

**Keystrokes *in progress* [D]:** the only in-progress primitive is per-key state — `CGEventSourceKeyState(stateID, key)`: "Return a Boolean value indicating the current keyboard state of a Quartz event source. If true, the key is down; if false, the key is up." That is a *held key*, not a composition buffer. Same for `CGEventSourceButtonState` for mouse.

**Unsent composer text is app-local [D]:** `NSTextInputClient` (AppKit header) is the input-method ↔ text-view protocol, and it defines `hasMarkedText`, `markedRange`, `setMarkedText:selectedRange:replacementRange:`, `attributedString`. The pre-commit ("marked") text lives in the *receiving app's* object; the protocol runs between the input method and the text view inside that app.
→ **[I]** No public system API returns another process's composer contents. Any "is the human mid-word" signal therefore has to come from inside the app that owns the composer.

## 2.3 Terminal level: can a TUI multiplexer see unsent composer input?

**tmux, what is documented [D]:**
- `capture-pane`: "Capture the contents of a pane… If `-p` is given, the output goes to stdout, otherwise to the buffer specified with `-b` or a new buffer if omitted." It reads the rendered grid (+ scrollback): "By default, up to 2000 lines are kept; this can be altered with the `history-limit` option."
- `send-keys`: the only input-direction API — "Send a key or keys to a window or client."
- `display-message -p` prints **formats** (session/window/pane IDs, `pane_current_command`, etc.), not input state.
- Client notifications include `%output`: "A window pane produced output."

**Answer [I, from the man page's command set]:** no documented tmux command or format exposes another pane's *pending input*. `capture-pane` shows what the inner program drew, which for an echoing TUI happens to include the composer line — but that is reading the app's output, not the app's input buffer, and it fails for any app that does not echo, uses the alternate screen (note `capture-pane -a`: "the alternate screen is used, and the history is not accessible"), or draws the composer somewhere not on screen.

**Two further limits [I]:** (a) tmux's *own* command prompt and status line are not panes, so `capture-pane` cannot see them; (b) tmux-visible "activity" is output, so a TUI animation masks a human who has stopped typing, and a static prompt cannot distinguish a human mid-sentence from an empty chair. See §1.6.

## 2.4 HCI: intent-to-act and dwell-time prediction

**Dwell time is not a hazard clock — the strongest empirical result I found [D].** Liu, White & Dumais, "Understanding Web Browsing Behaviors through Weibull Analysis of Dwell Time", SIGIR 2010 (Microsoft Research): fitted Weibull shape parameter *k* < 1 on **98.5% of pages**, i.e. "negative aging", "a decrease in the failure rate over time". Their reading: "some 'screening' is carried out at the early stage of browsing a page, and the rate of subsequent abandonment decreases over time… once the page survives the screening… the abandonment rate decreases."
→ **The longer someone has been quiet on a page, the *less* likely they are to leave it [D as the paper's finding].** This is the direct empirical contradiction of "silent for N minutes ⇒ the human is done with this". A silence threshold set on the assumption that dwell hazard rises with time has the sign backwards **[I]**.

**Attention is inferred under uncertainty, and the action is chosen by expected utility [D].** Horvitz, Kadie, Paek & Hovel, "Models of attention in computing and communication", CACM 46(3), Mar 2003:
- "we may often be uncertain about a user's attentional focus and workload in light of observations, and about the value of alternate actions in different contexts. Thus, we turn to models that can be harnessed to reason about a user's attention and about the ideal attention-sensitive actions to take under uncertainty."
- The architecture fuses many signals (calendar, device interaction, app focus, ambient acoustics, head pose) into a probability distribution over attentional state, then "weighs the expected costs and benefits of alerting".
- The pattern most relevant here is **bounded deferral**: "a local device commits to relaying a message that it has received before a message-specific deadline is reached; the device does its best to find a good time for interruption within the allotted period."
→ Formally: a **hard deadline for the action, plus best-effort timing within it** — not a single silence threshold that both decides *whether* and *when* **[I]**.

**Keyboard events were always one signal among several [D]:** the same paper describes Quartet as examining "keyboard events, an analysis of the content and the coherence of natural language parsing, and a visual pose analysis to ascertain the attentional status of the user". No system in that line of work treats keystrokes alone as intent **[I]**.

**Pauses are evidence of thinking, not of absence [D]:** the keystroke-dynamics literature uses pauses as *load* signals — e.g. Heilmann & Neumann, "Dynamic pause assessment of keystroke logged data for the detection of complexity in translation and monolingual text production" (ACL Anthology W16-4111), and Vizer, "Detecting cognitive and physical stress through typing behavior" (CHI EA 2009). Both treat a long inter-keystroke interval as a marker of cognitive effort.
→ A pause is compatible with "thinking hard about the reply", "reading", "distracted", and "gone". The signal does not separate them **[I]**.

---

## Signal → what it actually proves → documented false-positive mode

| Signal | What it actually proves | Documented false-positive mode |
|---|---|---|
| systemd `RuntimeMaxSec=` | Wall clock elapsed since start | Doc offers `EXTEND_TIMEOUT_USEC` to escape it — i.e. "expired" ≠ "hung" [D: systemd.service(5)] |
| systemd `TimeoutStartSec=` | No readiness notification was sent in time | Slow-but-correct start is killed; response is configurable (`TimeoutStartFailureMode=terminate|abort|kill`) [D] |
| systemd `WatchdogSec=` | The `WATCHDOG=1` loop ran within the interval | Proves the pinger, not the work; restarts rate-limited by `StartLimitBurst=` because loops happen [D] |
| K8s liveness probe failing `failureThreshold`× | Probe endpoint returned failure N times | "restarting of container under high load… cascading failures" [D: k8s docs caution] |
| K8s node `--node-monitor-grace-period` (50s) | No node status update for 50s | Doc mandates it be N×`nodeStatusUpdateFrequency` — a single missed report is normal [D] |
| TCP keepalive probe unanswered | Nothing about the peer | RFC 9293 MUST-29: "MUST NOT interpret failure to respond to any specific probe as a dead connection" [D] |
| TCP half-open (silence on an idle socket) | Only that nothing was sent | "will automatically become reset if an attempt is made to send data in either direction" — cure is send, not wait [D] |
| Hardware watchdog not pinged | The ping loop stopped | If the daemon crashes and nowayout is off, the watchdog is *disabled* and never fires [D: kernel watchdog-api] |
| Dead-man's switch (no ping within period+grace) | A scheduled ping did not arrive | Late job vs. dead job vs. broken network are indistinguishable; vendor answer is a grace window [D: healthchecks.io] |
| tmux `monitor-silence` | No pane *output* for N seconds | Spinner never trips it; a drawn prompt trips it instantly whether or not a human is there [I from `%output` = "pane produced output"] |
| CI no-output timeout (CircleCI 10 min) | No stdout for 10 min | Vendor: "users… intend for a part of their build to continue beyond 10 minutes without giving output, but the system kills the process/job" [D] |
| Slack `user_typing` | A client chose to emit a typing event | No expiry, no stop event, RTM-only; consumer must invent a decay window [D + I] |
| Discord Typing Start | A client sent TYPING_START | Stop is "somewhat heuristically… no activity for 5 to 10 seconds" [D, community answer in official repo] |
| Matrix `m.typing` | A client holds an unexpired lease it renews every ≤20–30s | Expiry is the designed normal end state; spec budgets a 5s renewal safety margin [D] |
| macOS `CGEventSourceSecondsSinceLastEventType` | Time since last CGEvent of that type, session-wide | Modifiers emit `kCGEventFlagsChanged`, not `kCGEventKeyDown`; says nothing about which app or whether text was entered [D + I] |
| macOS `CGEventSourceKeyState` | A specific key is currently down | Held key ≠ composition in progress; no text content [D] |
| App composer contents (unsent) | — | `NSTextInputClient` marked text is app-local; no public cross-process API [D for the protocol's location; I for the absence] |
| tmux `capture-pane` | What the inner program *drew* | Fails for non-echoing apps, alternate screen, off-screen composers; tmux's own prompt isn't a pane [D + I] |
| Web dwell time as "user still engaged" | Time since last navigation | Weibull k<1 on 98.5% of pages: abandonment hazard *decreases* with dwell — long silence predicts staying, not leaving [D: Liu/White/Dumais SIGIR 2010] |

---

## Contradictions

1. **"Silence means failure" vs. "silence means health".** Hardware watchdogs and dead-man's switches treat silence as the failure signal; keepalive/HTTP health checks treat *non-silence* (a reply) as the health signal. Both are documented and both are correct in their own scope. The difference is who the pinger is: in the watchdog case the workload pings itself, so a missed ping really is the workload's own report [I]. No source I found states this reconciliation; it is my reading of §1.4 vs §1.3.
2. **K8s docs say liveness probes are dangerous when misconfigured, while also shipping `failureThreshold` default 3 with `periodSeconds` 10** — i.e. the default is a 30s silence trigger, close to the 8–30s VM-pause window that CloudNativePG #10423 shows causes spurious failover. The docs' caution and the default coexist without the docs resolving it [D that both exist; I that they are in tension].
3. **corosync's effective timeout ≠ configured timeout.** Bugzilla 1870449 QA shows `totem.token` = 1000 ms configured but 1650 ms at runtime on a 3-node cluster (and 3650 ms for the 3000 ms setting). Anyone reasoning about "silent for N" from the config value is reasoning about a number the system does not use [D].

## Missing evidence

- **[U] Slack:** no primary source found describing *how* the Slack client decides a user is typing (keystroke vs. composer-non-empty), or any published accuracy/decay figure. The event exists; its detection method is undocumented.
- **[U] Discord:** the "5 to 10 seconds" stop heuristic is a maintainer answer in the docs repo discussion #3523, not spec text. No official statement of client-side send cadence was found in the current gateway-events page.
- **[U]** No Apple documentation found that specifies the *latency* or *sampling* semantics of `secondsSinceLastEventType` (e.g. whether it is exact or tick-quantised), nor whether secure-input mode affects it. Not tested empirically here.
- **[U]** No published HCI study found that measures the accuracy of "user is about to send a message" prediction from typing pauses. The dwell-time literature (§2.4) is about page abandonment, which is adjacent, not the same task. The gap is real: I found the *components* (pause = load, dwell = negative aging) but not the specific predictor.
- **[U]** GitHub 2011 postmortem exact date — page text gives "early Saturday morning"; image filenames imply 2011-10-03/04.
- **[U]** Prometheus Alertmanager's always-firing `watchdog` alert was considered as a dead-man's-switch primary source but I could not retrieve its reference text; omitted rather than cited loosely.

## Sources

**Kept**
- RFC 9293 §3.5.1, §3.8.4 (STD 7, Aug 2022) — https://www.rfc-editor.org/rfc/rfc9293.txt — normative MUST-29 and the half-open definition; the strongest single statement in the brief.
- RFC 1122 §4.2.3.6 — https://www.rfc-editor.org/rfc/rfc1122.txt — the *reason* keepalive is out of TCP ("perfectly good connections to break during transient Internet failures").
- systemd.service(5) — https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html — `RuntimeMaxSec`, `TimeoutStartSec`, `TimeoutStartFailureMode`, `WatchdogSec`, `EXTEND_TIMEOUT_USEC`, `RuntimeRandomizedExtraSec`.
- systemd.unit(5) — https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html — `StartLimitIntervalSec`/`StartLimitBurst` as documented restart-loop defence.
- Kubernetes probes concept — https://kubernetes.io/docs/concepts/workloads/pods/probes/ — caution block, `failureThreshold` semantics, `Unknown` result, readiness-before-kill pattern.
- kube-controller-manager reference — https://kubernetes.io/docs/reference/command-line-tools-reference/kube-controller-manager/ — `--node-monitor-grace-period` sizing rule.
- Linux watchdog API — https://www.kernel.org/doc/html/latest/watchdog/watchdog-api.html — ping semantics, magic close, `NOWAYOUT`, pretimeout.
- tmux(1) — https://man.openbsd.org/tmux.1 — `monitor-silence`, `alert-silence`, `capture-pane`, `history-limit` (2000), `%output`.
- CircleCI: no-output timeout — https://support.circleci.com/en/articles/15090603-build-has-hit-timeout-limit — vendor's own statement of the false positive.
- GitHub Actions limits — https://docs.github.com/en/actions/reference/limits — 6h wall-clock job limit.
- GitLab CI/CD settings — https://docs.gitlab.com/ci/pipelines/settings/ — 60 min default job timeout, 24h pending drop.
- Healthchecks.io "Configuring Checks" — https://healthchecks.io/docs/configuring_checks/ — Period + Grace Time as the dead-man's-switch parameters.
- GitHub, "Recent Load Balancer Problems" — https://github.blog/news-insights/recent-load-balancer-problems/ — vendor postmortem: heartbeat timeouts on healthy hosts → STONITH.
- Red Hat Bugzilla 1870449 — https://bugzilla.redhat.com/show_bug.cgi?id=1870449 — premature failover from short token timeout; effective-vs-configured timeout data.
- cloudnative-pg issue #10423 — https://github.com/cloudnative-pg/cloudnative-pg/issues/10423 — failover on a single 30s HTTP timeout during VM pause; fix = require a second signal.
- Patroni dynamic configuration — https://patroni.readthedocs.io/en/latest/dynamic_configuration.html — `ttl` "length of time before initiation of the automatic failover process", `retry_timeout`, and the invariant `loop_wait + 2*retry_timeout <= ttl`.
- Slack `user_typing` — https://docs.slack.dev/reference/events/user_typing — payload shape, RTM-only.
- Slack legacy RTM — https://docs.slack.dev/legacy/legacy-rtm-api — RTM unavailable to modern apps.
- Discord Gateway Events — https://github.com/discord/discord-api-docs/blob/main/developers/events/gateway-events.mdx — "Typing Start" fields; no stop event.
- Discord docs discussion #3523 — https://github.com/discord/discord-api-docs/discussions/3523 — "somewhat heuristically… 5 to 10 seconds".
- Matrix typing notifications module — https://github.com/matrix-org/matrix-spec/blob/main/content/client-server-api/modules/typing_notifications.md — the lease model, 20–30s renewal, 5s margin, "the server does not remember".
- Matrix typing API schema — https://github.com/matrix-org/matrix-spec/blob/main/data/api/client-server/typing.yaml — `typing` + `timeout` ms.
- `CGEventSource.h` (macOS SDK) — https://github.com/phracker/MacOSX-SDKs/blob/master/MacOSX10.15.sdk/System/Library/Frameworks/CoreGraphics.framework/Versions/A/Headers/CGEventSource.h — exact C signatures, state tables, `kCGEventFlagsChanged` note, `CGEventSourceKeyState`.
- Apple reference, `secondsSinceLastEventType(_:eventType:)` — https://developer.apple.com/documentation/coregraphics/cgeventsource/secondssincelasteventtype(_:eventtype:) — Swift signature, 10.4+.
- `NSTextInputClient.h` (AppKit SDK) — https://github.com/phracker/MacOSX-SDKs/blob/master/MacOSX10.15.sdk/System/Library/Frameworks/AppKit.framework/Versions/C/Headers/NSTextInputClient.h — marked text lives in the receiving app.
- Liu, White & Dumais, SIGIR 2010 — https://www.microsoft.com/en-us/research/wp-content/uploads/2010/10/SIGIR2010-DwellTimeModel.pdf — Weibull k<1 on 98.5% of pages; negative aging.
- Horvitz, Kadie, Paek & Hovel, CACM 46(3) 2003 — https://erichorvitz.com/Models_of_attention_in_computing.pdf — attention under uncertainty, cost of interruption, bounded deferral.
- Heilmann & Neumann, ACL W16-4111 — https://aclanthology.org/W16-4111/ — pauses as cognitive-effort markers.
- Vizer, CHI EA 2009 — https://doi.org/10.1145/1520340.1520440 — typing behaviour as a stress/load signal.

**Rejected / deprioritised**
- oneuptime.com, hackernoon, heyoncall.com, queuey.ai, stackinsight.substack.com blog posts on liveness-probe restart storms — secondary retellings; the Kubernetes docs caution block and the CloudNativePG issue carry the same claim with authority.
- Stack Overflow / CircleCI forum threads on `no_output_timeout` — replaced by CircleCI's own help-centre articles.
- `apple-docs.everest.mt` mirror, `leopard-adc.pepas.com` Quartz reference — third-party mirrors; used the SDK header instead.
- slack_sdk / bolt-js source snippets — the API reference page was sufficient.
- `onenoughtone.com` "Design Discord" explainer — SEO content, unverifiable; replaced by the official docs repo discussion.
- `mianshi.idocdown.com`, `webspecification.com` TCP keepalive pages — blog-of-a-blog; RFC 9293 supersedes.

## Next steps

Only if a decision hinges on it: (a) measure `CGEventSourceSecondsSinceLastEventType` accuracy against real keystrokes, including secure-input and modifier-only sessions, since Apple documents no sampling semantics; (b) look for a primary HCI source on *send-intent* prediction (the gap in §2.4) — the dwell-time and pause literatures are adjacent, not the same task.
