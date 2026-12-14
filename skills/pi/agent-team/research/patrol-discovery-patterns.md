# Patrol discovery: does any mature system adopt a running process/agent it did not start?

Legend: **[D]** direct evidence (quote/paraphrase traceable to the cited primary doc) · **[I]** researcher inference · **[U]** unverified.

**Bottom line.** Adoption of a *running* thing exists in exactly two families, and both require a pre-existing handle the adopter already holds: (a) PID/cgroup handoff (`systemd` scope + `PIDs`, `gdb -p`, `reptyr`, `strace -p`) and (b) session handoff to a client of the *same* supervisor (`tmux attach`, `docker attach`, `claude attach`). Every system that enrolls *without* a handle — Puppet, Chef, Ansible-pull, Fleet, Wazuh, SPIRE — does it by having the target present a **secret or attested identity**, never by the controller discovering the target. No system found discovers an unowned running process, claims it, and then acts on its behalf. [I]

---

## 1. Process supervisors: adoption primitives and their guards

### 1.1 systemd — scope units *are* an adoption primitive; it is not a discovery primitive [D]

`systemd.io/CONTROL_GROUP_INTERFACE/` (authored by Lennart Poettering):

> "**Scopes** encapsulate a number of processes that are started and stopped by arbitrary processes via fork(), and then registered at runtime with PID1." [D]

> "The `PIDs` field of scope units … is used for construction of the scope only and **specifies the initial PIDs to add to the scope object**." [D]

So systemd *can* take a running PID under management via `StartTransientUnit()` + `PIDs`. What it cannot do is find one. [I]

Guards/limits documented in the same page:
- Scope units "may only be created at runtime via API calls to PID 1, but not from unit files on disk." [D]
- "Scope units have no 'main' process: all processes in the scope are equivalent … it is also the job of that process to collect their exit statuses" (`systemd.scope(5)`, https://www.freedesktop.org/software/systemd/man/latest/systemd.scope.html). [D]
- Ownership is explicit: the creator may set the `Controller` property to its own D-Bus name, and systemd then sends `RequestStop()` instead of `SIGTERM`; `Abandon()` marks the scope as no longer managed. [D] — *this is the closest thing in systemd to "the user declared it mine": a named controller bus name.*

No documented "adopt an existing service" path exists. A request for exactly that (systemd issue #11517, "check if process is alive on reset failure if a pidfile is specced") is an open feature request, not a feature. [D] https://github.com/systemd/systemd/issues/11517
The authoritative mailing-list statement ("systemd only monitors processes that it launched itself") could **not** be fetched — lists.freedesktop.org returned HTTP 403 and the marc.info mirror returned 410. Treated as [U]; the scope-unit mechanism above is the primary-source substitute. [U]

### 1.2 Tools that attach to an already-running PID

| Tool | What it requires of the target | Documented warning / guard | Src |
|---|---|---|---|
| `reptyr PID` | Target must be ptrace-attachable; must not share a process group with siblings | "On Ubuntu Maverick and higher, this ability is disabled by default for security reasons" — needs `kernel.yama.ptrace_scope=0`. Known limit: "if you background it, you will still have to run `bg` or `fg` in the old terminal"; `^C`/`^Z` still processed on the old terminal | https://github.com/nelhage/reptyr (README) [D] |
| `reptyr` (cont.) | Target must not have spawned subprocesses | `Process 4646 (pkgmk) shares 4604's process group. Unable to attach.` | https://github.com/nelhage/reptyr/issues/24 [D] |
| `gdb -p PID` | "You must also have permission to send the process a signal"; executable must match the loaded exec-file | "The first thing GDB does after arranging to debug the specified process is to **stop it**." Exiting GDB detaches; using `run` **kills** the attached process. `exec-file-mismatch` defaults to `ask` | https://sourceware.org/gdb/current/onlinedocs/gdb.html/Attach.html [D] |
| kernel (Yama) — the real gate on all of the above | Predefined relationship with the inferior | Mode 1 restricts `PTRACE_ATTACH` to descendants, or `CAP_SYS_PTRACE` ("gdb --pid=PID" as root), or the target opting in via `prctl(PR_SET_PTRACER, pid)`. Motivation quoted: "if one application (e.g. Pidgin) was compromised, it would be possible for an attacker to attach to other running processes … to extract additional credentials" | https://docs.kernel.org/admin-guide/LSM/Yama.html [D] |
| `docker attach CONTAINER` | Container already managed by dockerd; attaches stdio only | Not adoption — the container was scheduled by Docker. Warnings: output is only ENTRYPOINT/CMD, so attach "can appear as if the attach command is hung"; `CTRL-c` sends `SIGKILL` unless `--sig-proxy` (default true) sends `SIGINT`; PID 1 in a container ignores default-action signals; ~1MB stdio buffer throttles the process | https://docs.docker.com/reference/cli/docker/container/attach/ [D] |
| `docker exec` | Runs a **new** process inside an existing container | Contrast case: exec is a new process, not adoption of an existing one | same [D] |
| `tmux attach` | Client must be able to open the server socket | "all sessions are managed by a single _server_"; "By default, the access list is empty and tmux creates sockets with file system permissions preventing access by any other user (and root). These permissions must be changed manually. Great care should be taken not to allow access to untrusted users even read-only." Socket dir `tmux-UID` "must not be world readable, writable or executable" | https://man7.org/linux/man-pages/man1/tmux.1.html [D] |

**Reading of this table:** in every case the adopter needs a *handle* (PID or container ID or socket path) plus an *authorization* (same UID, `CAP_SYS_PTRACE`, target opt-in, socket permissions). None of them enumerate and pick. [I]

---

## 2. Auto-enrollment in fleet/config management

| System | Eligibility signal (what makes a node enrollable with no human) | Vendor-documented risk language | Src |
|---|---|---|---|
| **Puppet, basic autosigning** | certname matches `autosign.conf` allowlist / FQDN glob | "**Because any host can provide any certname when requesting a certificate, basic autosigning is insecure. Use it only when you fully trust any computer capable of connecting to the primary server.**" | https://help.puppet.com/core/current/Content/PuppetCore/config_file_autosign.htm [D] |
| **Puppet, policy-based autosigning** | External executable gets certname + CSR on stdin, exits 0/non-zero. Real signals: per-node PSK, cloud instance UUID checked against the provider API, query to provisioning system/CMDB | "If an attacker can impersonate a legit user to the API and get a list of node UUIDs, or if they can create a rogue node in your account, they can acquire a signed certificate." Also DoS: "it's possible for them to tie up all available Puppet primary server threads and deny service to other agents" | https://help.puppet.com/core/current/Content/PuppetCore/ssl_policy_based_autosigning.htm [D] |
| **Chef, validator key (legacy)** | Shared org-wide `validator.pem` shipped to the node; any holder can register a client | "Shortcomings of the legacy validator process are: All users share the same key for bootstrapping new systems; Key sharing makes key rotation difficult, if it's compromised or if an employee leaves the organization." Chef now defaults to validatorless (per-node key generated and transferred) | https://docs.chef.io/client/18/install/install_bootstrap/ [D] |
| **Ansible pull mode** | Node runs `ansible-pull` from cron against a repo; playbook chosen by FQDN, then hostname, then `local.yml`. Eligibility = repo read access + a matching playbook filename | Inverts push into pull ("near-limitless scaling potential"). Guard offered: `--verify-commit` "verify GPG signature of checked out commit, if it fails abort running the playbook". Explicit non-guard: "None of the CLI tools are designed to run concurrently with themselves, you should use an external scheduler and/or locking" | https://docs.ansible.com/ansible/latest/cli/ansible-pull.html [D] |
| **Fleet / osquery** | Enroll secret presented at enroll time; fleet assignment follows *which secret* was used | "**An enroll secret lets anyone enroll a host into that fleet. It doesn't expire, can't be single-use, and isn't rate limited.**" Mitigation shipped: one-time device-scoped secrets "bound to the host's hardware UUID and serial number, so it can't be used to enroll any other device"; rejections logged as `host_enrollment_rejected` with reasons `one_time_secret_spent`, `one_time_secret_identifier_mismatch`, `uuid_of_another_mdm_host` | https://fleetdm.com/guides/enroll-linux-hosts-on-first-boot-with-cloud-init ; https://fleetdm.com/guides/enroll-hosts [D] |
| **Wazuh (authd)** | Agent contacts manager on TLS 1515; `<remote_enrollment>` **defaults to `yes`** | Defaults are permissive: `use_password` defaults to `no`; `ssl_agent_ca` "If it is not set, the Wazuh manager does not verify agent certificates"; `<force><enabled>yes</enabled>` replaces an existing agent with the same name/IP. The documented guard is opting into password or CA verification | https://documentation.wazuh.com/current/user-manual/reference/ossec-conf/auth.md [D] |
| **SPIFFE/SPIRE node attestation** | Proof only the node could hold: cloud instance identity document, TPM/HSM private key, Kubernetes service-account token, deployed server cert, or a server-generated one-time `join_token` | Attestation replaces a shared secret rather than removing trust: "All node attestors interrogate a node and its environment for pieces of information that only that node would be in possession of". Node selectors from the attestor become the agent's SPIFFE ID selectors — i.e. the attested attributes *are* the ownership claim | https://spiffe.io/docs/latest/spire-about/spire-concepts/ ; https://github.com/spiffe/spire/blob/master/doc/SPIRE101.md [D] |

---

## 3. Service discovery + health checking

- **Consul — the agent is the ownership boundary, and it overwrites the catalog.** "Consul treats the state of the agent as authoritative. If there are differences between the agent's view and the catalog view, the agent uses its local view." Anti-entropy runs every 1–4 minutes by cluster size and "re-populate[s] the service catalog, even in the case of complete data loss." [D] https://developer.hashicorp.com/consul/docs/concept/consistency
  - Consequence: a service registered directly against `/catalog/register` for a node that *has* a Consul agent gets corrected away. The documented workaround is to register with a `Node`/`Address` that is not an agent in the cluster. [D] https://developer.hashicorp.com/consul/api-docs/catalog — this is the closest thing to an anti-takeover rule in Consul.
- **Consul — what happens when a discovered service stops responding.** Health checks go `critical`; with `deregister_critical_service_after` set, "If a check is in the critical state for more than this configured value, then its associated service (and all of its associated checks) will automatically be deregistered. The minimum timeout is 1 minute, and the process that reaps critical services runs every 30 seconds." [D] https://developer.hashicorp.com/consul/docs/reference/service/health-check
  - So Consul *removes* the unhealthy instance from discovery. It does not restart it, reschedule it, or take it over. [I]
- **Consul catalog sync is mirroring, not takeover.** consul-k8s `sync-catalog` has `--to-consul` and `--to-k8s` flags; synced services become discoverable "like any other service within the Consul datacenter." [D] https://developer.hashicorp.com/consul/docs/register/service/k8s/service-sync — no doc describes Consul acting on a Kubernetes workload.
- **Kubernetes — the kubelet only probes containers it started.** "Based on the probe results, Kubernetes can restart unhealthy containers or stop sending traffic to containers that are not ready." Liveness failure past `failureThreshold` → "the kubelet restarts that container"; readiness failure → "the kubelet continues running the container that failed checks … sets the `Ready` condition on the Pod to `false`." Documented caution: "Incorrect implementation of liveness probes can lead to cascading failures." [D] https://kubernetes.io/docs/concepts/workloads/pods/probes/

**Is there a documented pattern for an external controller taking over a workload it did not schedule?** None found in Consul or Kubernetes docs. Kubernetes is explicitly the reverse: controllers *create* Pods and then own them via ownerReferences; there is no supported "adopt a foreign Pod" verb. [I, from absence across the pages cited]

---

## 4. Agent-specific registries

| Surface | What it is | Does it attach to a running agent? | Src |
|---|---|---|---|
| **A2A Agent Card** | JSON capability/endpoint document at `https://{domain}/.well-known/agent-card.json` (RFC 8615) | **No.** It describes an endpoint. "The current A2A specification does not prescribe a standard API for curated registries." Discovery strategies are: well-known URI, curated registry, direct configuration | https://a2a-protocol.org/latest/topics/agent-discovery [D] |
| **MCP Registry** | "the official centralized metadata repository for publicly accessible MCP servers"; `server.json` metadata pointing at npm/PyPI/Docker packages | **No.** Metadata only: "The MCP Registry **does not** support private servers"; "The MCP Registry is not intended to be directly consumed by host applications." Trust = reverse-DNS namespace auth (GitHub/DNS/HTTP challenge) | https://modelcontextprotocol.io/registry/about [D] |
| **Claude Code `claude attach <id\|name>`** | "Attach to a **background session** in this terminal." | **Yes — this is a real attach-to-a-running-agent feature.** Sessions run under a supervisor process; "Each session is its own Claude Code process under the supervisor". Session ID "is its directory name under `~/.claude/jobs/`"; running sessions are listed in `~/.claude/daemon/roster.json`. `claude agents --cwd <path>` scopes to sessions started under a path. Attach is scoped by `CLAUDE_CONFIG_DIR` — "the supervisor uses that directory instead of `~/.claude` and runs as a separate instance with its own sessions" | https://code.claude.com/docs/en/cli-reference ; https://code.claude.com/docs/en/agent-view [D] |
| **Codex CLI** | `codex resume [--last\|--all\|<id>]` reopens a *transcript*, keyed to a thread id **plus** working directory | No live-process attach documented. **Low confidence** — only search summaries of `learn.chatgpt.com/docs/developer-commands` were available; primary page not fetched | [U] |
| **Devin** | Session API with org RBAC (`session.view` grant, `ViewOrgSessions`); "attachments" are *file uploads*, not process attach | No attach feature found. **Low confidence** — primary pages not fetched | [U] |
| **Cursor** | Not investigated beyond absence in searches | — | [U] |

Explicit answer for the record: **A2A and MCP have no "attach to a running agent" surface.** The only documented live-attach feature found in any agent product is Claude Code's `claude attach`. [D/I]

---

## 5. Adoption boundaries — the real substitute for "the user declared it mine"

This is the core finding. Ranked by strength of the signal:

1. **A handle the adopter already holds.** `systemd` scope `PIDs`; `gdb -p` / `reptyr` / `strace -p` PID. Ownership is proven by *possession of the identifier*, nothing more. [D]
2. **Kernel-enforced relationship.** Yama `ptrace_scope=1` allows attach only from an ancestor, or with `CAP_SYS_PTRACE`, or where the target called `prctl(PR_SET_PTRACER, pid)`. The target can refuse. This is the only mechanism found where *the target consents to being adopted*. [D]
3. **Filesystem/namespace ownership.** tmux: socket in `/tmp/tmux-UID`, mode-restricted, "preventing access by any other user (and root)". Claude Code: `CLAUDE_CONFIG_DIR` / `~/.claude/jobs/<id>` — the session belongs to whoever owns that config dir. [D]
4. **A pre-shared secret delivered out of band.** Fleet enroll secret, Wazuh `authd.pass`, Chef validator key. Weakest: it is a bearer token, so it answers "is this allowed in?" not "is this the machine I meant?" Fleet's own docs say so. [D]
5. **Attested hardware/platform identity.** SPIRE node attestation selectors (AWS instance ID, TPM key, k8s SA token); Puppet policy-based autosigning over a cloud instance UUID. Strongest: the claim is checked against a third party the attacker does not control. Puppet documents the residual: "your autosigning security is as good as the security of the cloud provider's API." [D]
6. **Namespace/label/annotation match.** Kubernetes selectors and Pod ownerReferences; Consul service tags. Notably, no doc found that lets a *third party* assert ownership via a label — labels are written by the workload or its scheduler, i.e. by the owner. [I]
7. **A named controller.** systemd's `Controller=` property on a scope: the unit names the bus name allowed to veto shutdown. The single clearest documented "this is mine, not yours" declaration in the set. [D]

**Inference [I]:** the substitute for "the user declared it mine" is never a declaration *about* the target; it is always either (a) the adopter holding a handle/namespace the target is already inside, or (b) the target proving an identity the adopter can check against a third party. Systems that tried the pure-declaration form (`autosign = true`, shared validator key, shared enroll secret) all now document that form as insecure and have moved to (b).

---

## (i) Pattern → adopts? → eligibility signal → documented guard

| Pattern | What it adopts | Eligibility signal | Documented guard |
|---|---|---|---|
| systemd scope unit | A running PID tree, into a cgroup + unit | `PIDs=` property on `StartTransientUnit()` | Creator may set `Controller=` (bus name) and `Abandon()`; scope has no main process, exit statuses stay with the forker |
| `gdb -p` / `strace -p` | A running process, for inspection | PID + signal permission | Yama `ptrace_scope`; `exec-file-mismatch=ask`; attaching stops the process; exit detaches |
| `reptyr` | A running process, into a new controlling terminal | PID + ptrace access | Yama `ptrace_scope=0` required (off by default on Ubuntu); refuses shared process groups |
| `docker attach` | stdio of an existing container's PID 1 | Container ID | Not adoption (Docker scheduled it); `--sig-proxy`, `--detach-keys`; PID-1 signal semantics |
| `tmux attach` | A client, to a server-owned session | Socket path in `/tmp/tmux-UID` | Socket perms deny other users and root; explicit warning against granting access "even read-only" |
| Puppet basic autosign | A node's CSR, signed without review | certname in `autosign.conf` | Vendor says insecure; `autosign = false` kill switch |
| Puppet policy autosign | A node's CSR, approved by executable | PSK / cloud instance UUID / CMDB lookup | "as good as your handling of the keys" / "as good as the security of the cloud provider's API" |
| Chef validator | A new node registering as a client | Shared org `validator.pem` | Deprecated in favour of per-node keys (validatorless default) |
| Ansible pull | A node pulling and applying its own config | Repo read access + FQDN/hostname/`local.yml` match | `--verify-commit` GPG; external locking is the operator's job |
| Fleet / osquery | A host, into a fleet | Enroll secret (fleet chosen by which secret) | One-time secrets bound to hardware UUID+serial; `host_enrollment_rejected` reasons |
| Wazuh authd | An agent, with a generated key | TLS connection to :1515 | `use_password`, `ssl_agent_ca` (off/unset by default), `<force>` replacement rules |
| SPIRE node attestation | A node agent, with a SPIFFE ID | Cloud identity doc / TPM key / k8s SA token / join token | Attestor-issued selectors become the parent ID; no selectors, no workload registration |
| Consul agent registration | Services on that node | Agent runs on the node | Agent state is authoritative and overwrites the catalog on anti-entropy sync |
| Consul health check | Nothing — it *removes* | Check status | `deregister_critical_service_after` (min 1m, reaper every 30s) |
| Kubernetes probes | Nothing — it restarts its *own* containers | Container in a Pod the kubelet scheduled | `failureThreshold`, `terminationGracePeriodSeconds`; vendor warns of cascading failures |
| A2A Agent Card | Nothing — capability advertisement | Well-known URI or registry | mTLS / network restriction / OAuth on the card endpoint; JWS signing |
| MCP Registry | Nothing — metadata | Reverse-DNS namespace | Namespace auth via GitHub/DNS/HTTP challenge; no private servers |
| Claude Code `claude attach` | A **running** background session, to this terminal | Session ID/name under your `CLAUDE_CONFIG_DIR` (`~/.claude/jobs/<id>`, `daemon/roster.json`) | Session ownership is config-dir scoped; separate supervisor per config dir; `--cwd` scoping |

---

## (ii) No precedent found

- **No system that discovers an unowned running process and then claims it.** Every adopter needs a PID, socket, container ID, secret, or attested identity supplied out of band. [I, from absence]
- **No systemd "adopt an existing service" feature.** Only an open feature request (#11517). [D]
- **No documented Consul or Kubernetes pattern for an external controller taking over a workload it did not schedule.** Kubernetes controllers create-then-own; Consul deregisters but never restarts. [I, from absence]
- **No A2A or MCP "attach to a running agent" surface.** Both are capability/metadata registries. [D]
- **No "agent registry" in any LLM-agent protocol that hands an agent's live process to another controller.** [D/I]
- **No label/annotation-based ownership assertion by a third party.** Labels are written by the workload or its scheduler. [I]

---

## Contradictions and gaps

- **systemd.** `systemd.scope(5)` and the CONTROL_GROUP_INTERFACE page together show scope units *can* adopt a live PID, which superficially contradicts the common claim "systemd cannot adopt a running process." Resolution: the claim is about *service* units and about *discovery*; the scope path is documented and real, but requires the PID up front. Recorded, not resolved away. [D/I]
- **Chef.** `docs.chef.io` now describes validator keys as legacy-but-supported while `chef.io/blog/validatorless-bootstraps` (2015) argues to delete them. Different vintages; not a factual conflict. [D]
- **Fleet.** Docs simultaneously describe shared enroll secrets as the normal path and as a security liability, with one-time secrets as opt-in settings (`mdm.apple_one_time_enroll_secrets`, `mdm.windows_one_time_enroll_secrets`). [D]
- **Missing primary evidence:** the Poettering mailing-list post (403/410); `learn.chatgpt.com` Codex docs and `docs.devin.ai` session semantics (search summaries only); Cursor entirely. Any claim resting on those is marked [U].

## Sources

**Kept**
- `systemd.io/CONTROL_GROUP_INTERFACE/` — the only primary statement of the scope/PIDs adoption primitive and `Controller=`/`Abandon()` ownership semantics.
- `systemd.scope(5)`, https://www.freedesktop.org/software/systemd/man/latest/systemd.scope.html — no-main-process semantics.
- https://sourceware.org/gdb/current/onlinedocs/gdb.html/Attach.html — attach requires permission, stops the process, `run` kills it.
- https://github.com/nelhage/reptyr + issues/24 — ptrace_scope dependency and shared-process-group refusal.
- https://docs.kernel.org/admin-guide/LSM/Yama.html — the authoritative "who may attach to whom" policy, incl. target opt-in via `PR_SET_PTRACER`.
- https://man7.org/linux/man-pages/man1/tmux.1.html — socket ownership as the adoption boundary.
- https://docs.docker.com/reference/cli/docker/container/attach/ — attach-vs-exec distinction and stdio caveats.
- https://help.puppet.com/core/current/Content/PuppetCore/config_file_autosign.htm and `ssl_policy_based_autosigning.htm` — quoted risk language, both forms.
- https://docs.chef.io/client/18/install/install_bootstrap/ — quoted validator shortcomings.
- https://docs.ansible.com/ansible/latest/cli/ansible-pull.html — pull-mode eligibility and `--verify-commit`.
- https://fleetdm.com/guides/enroll-linux-hosts-on-first-boot-with-cloud-init + https://fleetdm.com/guides/enroll-hosts — quoted enroll-secret risk and one-time-secret design.
- https://documentation.wazuh.com/current/user-manual/reference/ossec-conf/auth.md — documented default-permissive authd.
- https://spiffe.io/docs/latest/spire-about/spire-concepts/ — node attestation as identity proof, selectors as ownership.
- https://developer.hashicorp.com/consul/docs/concept/consistency and `/docs/reference/service/health-check` — agent-authoritative catalog, deregistration reaper.
- https://kubernetes.io/docs/concepts/workloads/pods/probes/ — kubelet restart/not-ready semantics and the cascading-failure caution.
- https://a2a-protocol.org/latest/topics/agent-discovery — no standard registry API; card is an advertisement.
- https://modelcontextprotocol.io/registry/about — metadata-only, no private servers.
- https://code.claude.com/docs/en/cli-reference and /docs/en/agent-view — `claude attach`, supervisor, roster, config-dir scoping.

**Rejected / deprioritized**
- unix.stackexchange.com, superuser.com, stackoverflow.com answers on systemd adoption — secondary; used only to locate the primary issue/thread.
- vulnpulse.app / changeriskintel.com CVE writeups on Puppet autosigning — SEO/aggregator, unverifiable dates; dropped in favour of Puppet's own docs.
- sharpskill.dev, turndevopseasier.com, adhdecode.com, termdeck.io, shaba.sh, hivra.cloud, splitnest.dev — blog-of-a-blog; excluded per scope.
- https://doc.jarvisuni.com/openai/codex/cli/features — third-party mirror of Codex docs; not primary.

## Next steps (most useful only)
1. Fetch `learn.chatgpt.com/docs/developer-commands` and `docs.devin.ai/api-reference/v3/sessions/*` directly to convert the two [U] rows in §4 to [D].
2. Get the Poettering mailing-list post via a working mirror to replace the [U] systemd "does not adopt" citation with a quote.
