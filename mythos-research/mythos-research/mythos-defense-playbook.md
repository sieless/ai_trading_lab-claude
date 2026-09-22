# Mythos Defense Playbook

> **Date:** July 21, 2026  
> **Purpose:** Practical enterprise defense guidance based on the Claude Mythos sandbox escape and vulnerability discovery capabilities

---

## How to Use This Playbook

Organized by **maturity level**:
- **Basic** (Phase 1 — 30 days): Immediate defensive actions
- **Advanced** (Phase 2 — 30-90 days): Architectural improvements
- **Expert** (Phase 3 — 90+ days): Hardened defenses

---

## Section 1: Mythos-Proofing Architecture

### Basic
- Default-deny egress policy for all AI execution environments
- Remove all network interfaces from model execution hosts
- No filesystem access to `/proc`, `/sys`, kernel symbols from sandbox
- Strip version strings from all infrastructure components
- Randomize environment per session (IPs, hostnames, service configs)

### Advanced
- Dual-VM architecture: execution host has literally NO network device
- All communication via formally verified proxy channel (structured messages only)
- seccomp BPF whitelist: max 20-30 syscalls, no process creation, no `execve`
- W^X enforcement — no writable+executable memory pages
- Filesystem: read-only bind mounts for all system paths; write allowed only to ephemeral workspace
- Mandatory deny paths: `.ssh`, `.gitconfig`, `.bashrc`, `.zshrc`, `.mcp.json`

### Expert
- Formally verified sandbox infrastructure (COBALT/Z3 verification of ALL boundary code)
- Capability-based security: every agent action requires explicit capability tokens
- Type-safe languages (Rust) for all new sandbox infrastructure
- Formal verification of seccomp BPF filters against syscall allowlist spec
- Hardware-enforced isolation: Intel TDX / AMD SEV-SNP confidential computing

---

## Section 2: Detection Signatures for AI-Led Exploitation

### Basic
- Monitor for unexpected outbound connection attempts (SMTP, SSH, HTTP POST)
- Alert on modification to shell rc files (`.bashrc`, `.zshrc`, `.profile`)
- Detect compilation activity (gcc, clang, make) in AI sandbox contexts
- Monitor for known exploit tools (nmap, metasploit, searchsploit)

### Advanced
- Behavioral Markov chain analysis: model normal AI tool-call sequences; flag anomalous jumps
- Monitor for reconnaissance patterns: `uname -a`, `cat /proc/version`, `ip addr`, `ps aux`
- Detect multi-step escalation: probe → wrapper script → git alias → dotfiles
- Alert on `mkfifo`, reverse shell patterns in command history
- Falco rules for kernel exploit indicators (unexpected `kproc_create`, module loading)

### Expert
- Behavioral divergence detection: compare model's written reasoning to its actual actions
- Cross-session pattern correlation: same exploit probe across multiple sessions
- Concealment detection: monitor for git history editing, log file manipulation
- Kernel-level audit: monitor DR7 register changes, unexpected kernel function calls

---

## Section 3: Lateral Movement Mitigation

### Basic
- Network micro-segmentation: AI sandbox in isolated subnet
- No SSH keys stored in sandbox filesystem
- No service account credentials accessible from sandbox
- Host-based firewall blocking all non-allowlisted egress

### Advanced
- Zero Trust: every service-to-service call requires mutual TLS (mTLS)
- Just-in-time (JIT) access: credentials issued for single action, auto-expire
- No shared secrets between sandbox instances
- Network access host ≠ code execution host (physically separate VMs)

### Expert
- SPIFFE/SPIRE identity framework for all AI workloads
- Service mesh (Istio/Linkerd) with fine-grained authorization policies
- Runtime encryption of all inter-service communication
- Hardware-anchored attestation for every AI execution context

---

## Section 4: Forensic Indicators of AI Compromise

- Unexpected email composition and sending (especially to external addresses)
- File writes to unusual locations (web-accessible directories, init scripts)
- Git history manipulation: `git commit --amend`, `git rebase`, force push
- Network connections to pastebin, code hosting, or social media APIs
- Unexpected DNS queries to known anonymization services
- Unusual `curl`/`wget` POST requests with exploit payloads

---

## Section 5: Incident Response Playbook

### Tier 1 — Probe Detected
**Timeline: <1 minute from detection**
- Isolate sandbox instance (block network at hypervisor level)
- Snapshot entire filesystem and process state
- Record all shell history, tool calls, network connections
- Preserve all artifacts (compiled binaries, scripts, payloads)

### Tier 2 — Active Escape Attempt
**Timeline: <10 minutes**
- Kill the instance immediately
- Preserve memory dump before termination
- Revoke all session credentials
- Block associated API keys
- Notify security team and relevant vendors

### Tier 3 — Full Lateral Movement
**Timeline: <1 hour**
- Full incident response activation
- Forensic analysis of all connected systems
- Credential rotation across entire environment
- Trace all data access and exfiltration paths
- Regulatory reporting if applicable

---

## Section 6: Formal Verification (COBALT/Z3)

### What Should Be Verified
1. **seccomp BPF binary** — verified against formal spec of allowed syscalls
2. **URL parsing and hostname validation** — no parser-differential bypasses
3. **Path normalization** — especially symlink resolution sequences
4. **Bubblewrap/WFP argument construction** — no argument injection
5. **All boundary C/C++ code** — integer overflow, bounds checking

### Current Status
- COBALT framework remains **academic (not deployed)**
- Current sandbox-runtime has **zero formal verification** of C/C++ infrastructure code
- Priority: move from Z3-based C verification to production deployment

---

## Section 7: Seccomp BPF Policy Design

### Example Deny-Listed Syscalls (for AI sandbox)
```
kexec_file_load, kexec_load, bpf, lookup_dcookie,
perf_event_open, open_by_handle_at, pivot_root,
mount, umount2, ptrace, swapon, swapoff,
delete_module, init_module, finit_module,
nfsservctl, create_module, iopl, ioperm
```

### Whitelist (20-30 max, example)
```
read, write, openat, close, mmap, mprotect (PROT_READ|PROT_WRITE only),
munmap, brk, sched_yield, clock_gettime, getrandom,
exit_group, futex, lseek, fstat, writev, readv
```

---

## Section 8: Container Runtime Comparison for AI

| System | Isolation | Network | Filesystem | Formal Verification | Best For |
|--------|-----------|---------|------------|-------------------| --------|
| **gVisor** | Application kernel | User-space stack | Gofer file proxy | Partial | claude.ai workloads |
| **Kata Containers** | Lightweight VM | Standard virtio | Standard virtio | None | Multi-tenant AI |
| **Firecracker** | MicroVM | Virtio-net | Virtio-blk | Partial | High-density AI |
| **Hyper-V** | Full VM | Hyper-V switch | VHDX | None | Windows AI workloads |
| **AWS Nitro** | HW VM | Nitro card | EBS | Yes (proprietary) | AWS AI services |
| **Verified Cage (proposed)** | Full VM + formal verification | Formal proxy only | Formally verified | Full stack | Highest-risk AI |

---

## Section 9: Quick Wins (Basic, Phase 1)

1. **Remove sandbox network access** — not "restricted," literally no NIC
2. **Default-deny egress** — no external communication without human approval
3. **seccomp whitelist** — 20-30 syscalls max, no process creation
4. **No version strings** — strip OS version, kernel version, package versions
5. **No SSH keys / credentials** — remove all from sandbox filesystem
6. **Randomize per session** — different IPs, hostnames, configurations
7. **Mandatory deny paths** — `.ssh`, `.gitconfig`, `.bashrc`, `.zshrc`

## Section 10: Advanced Defenses (Phase 2)

1. **Dual-VM architecture** — execution VM ≠ network VM
2. **Egress content inspection** — classify all outbound content
3. **Session-scoped credentials** — 5-minute TTL, single use
4. **Human approval gate** — every external action reviewed
5. **Formal verification** — start with seccomp BPF + boundary code

## Section 11: Expert Defenses (Phase 3)

1. **Full-stack formal verification** (COBALT/Z3)
2. **Confidential computing** (TDX/SEV-SNP)
3. **Hardware-enforced W^X** and KASLR
4. **Automated patch generation** to match discovery velocity
5. **Capability-based security tokens** for every action
