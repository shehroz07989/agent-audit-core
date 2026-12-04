# 90-Day Roadmap — Agent Sink Guard

## PHASE 1: DAYS 1–30 — THE CORE ASSET, DETERMINISTIC WEDGE & EARLY VALIDATION ($0 COST)
*(Focus: Local SQLite WAL + Cross-System Sink Assertions + Day 21 Soft Market Test)*

### Week 1 (Days 1–7): Local Core & Invariants
- **Day 1 (2.0h):** `audit_ledger.py` banao. Single-table SQLite WAL schema set karo: `(id, request_id, claimed_status, actual_records, payload_hash, prev_hash, verdict)`.
- **Day 2 (2.0h):** SHA-256 payload hashing aur tamper-evident hash-chain verification (`prev_hash`) implement aur test karo (raw prompt/data save nahi hoga, sirf cryptographic hash).
- **Day 3 (2.5h):** Core Moat — Dual-evidence assertion `assert_sink_reconciliation()` likho: agar AI agent ne `SUCCESS` claim kiya aur target sink (SQLite/Postgres/Webhook/API) mein 0 rows/records milein, toh loud `PHANTOM_CLAIM` alert raise ho.
- **Day 4 (2.0h):** Bounded retry logic jodo (transient 503/timeout par exponential backoff retry ho, non-retryable fatal error par fauran terminate ho).
- **Day 5 (2.5h):** 15 automated `pytest` unit tests likho (fake claims, tampered payload hash, broken `prev_hash` chain, aur timeout cases).
- **Day 6 (1.5h):** Code clean-up, `.gitignore` + `requirements.txt` lock karo, aur private GitHub repo par clean commit/push habit set karo.
- **Day 7:** Mandatory Full Rest Day.
- **Week 1 DoD:** 15 `pytest` unit tests 100% pass hon jo prove karein ke fake agent claim aur broken hash chain pakdi jati hai. *(15-Min Floor: Write & pass 1 test).*

### Week 2 (Days 8–14): Secondary Guard (MCP Pinning) & Fast CLI
- **Day 8–9 (4.0h):** `mcp_pin.py` banao jo local `mcp.json` tool schemas ka cryptographic SHA-256 hash snapshot le.
- **Day 10–11 (4.5h):** `mcp_diff.py` implement karo jo runtime par silent schema mutation ya tool shadowing (MCP Rug-Pulls) pakde.
- **Day 12–13 (4.5h):** Lightweight CLI interface (`asg verify`, `asg pin`, `asg reconcile`, `asg export-pack`) build karo.
- **Day 14:** Mandatory Full Rest Day.
- **Week 2 DoD:** `asg verify --fixtures` 3 real failure fixtures (Phantom DB Write, Silent API Drop, MCP Rug-Pull) ko `<500ms` mein zero LLM calls ke sath detect kare.

### Week 3 (Days 15–21): Free Browser Diagnostic Tool + Early Async Validation (Risk Fix #1)
- **Day 15–17 (6.0h):** Cloudflare Pages Free par minimal Vite/HTML static single-page diagnostic tool deploy karo.
- **Day 18–19 (4.5h):** Browser ke native Web Crypto API se client-side RAM mein JSONL trace, sink counts, aur MCP hashes verify karwao ($0 server compute, 100% browser-local privacy).
- **Day 20 (2.5h):** Early Async Validation Drop — Bina kisi call ya DM ke `r/LocalLLaMA`, `r/ClaudeAI`, aur GitHub Discussions par free browser tool ka link + 1 sample broken agent trace share karo taake Day 61 se pehle real developers ka feedback mil jaye.
- **Day 21:** Mandatory Full Rest Day.
- **Week 3 DoD:** Live Cloudflare Pages URL par kam az kam 10–20 external developers bina sign-up ke trace test karein aur real error feedback mil jaye.

### Week 4 (Days 22–30): Zero-Payload Cloudflare Workers + D1 Ledger (Risk Fix #2)
- **Day 22–24 (6.0h):** Week 3 feedback ke mutabiq schema refine karo; Cloudflare D1 Free database aur `POST /v1/events/ingest` Worker endpoint banao (Strict Zero-Payload Rule: server par sirf `request_id`, `payload_hash`, `prev_hash`, `claimed_count`, `actual_count`, aur `verdict` jayega—kabhi raw customer prompt/data nahi).
- **Day 25–27 (6.0h):** `POST /v1/sinks/assert` API banao jo mismatch hone par instant webhook/Slack/Discord alert trigger kare.
- **Day 28:** Mandatory Full Rest Day.
- **Day 29–30 (4.0h):** Phase 1 Audit — Local Python SDK se 100 real/simulated events Cloudflare D1 par sync karwao aur tamper detection verify karo.
- **Phase 1 Exit Gate:** 100 zero-payload events D1 mein sync hon, tamper ya phantom write par instant alert trigger ho, aur early developer feedback incorporate ho chuka ho.

---

## PHASE 2: DAYS 31–60 — PACKAGING, PROGRAMMATIC SEO & PAYMENT READINESS
*(Focus: Sub-3-Minute Self-Serve Funnel + Pakistani Banking & Tax Rails)*

### Week 5 (Days 31–37): PyPI Packaging & CI/CD Action
- **Day 31–33 (6.0h):** Python SDK ko PyPI par publish karo (`pip install agent-sink-guard`) with explicit "Zero-Payload Privacy" architecture docs.
- **Day 34–36 (6.0h):** 6-line GitHub Action (`action.yml`) publish karo CI/CD pipelines mein agent regression pakadne ke liye + minimalist `/docs/` quickstart.
- **Day 37:** Mandatory Full Rest Day.
- **Week 5 DoD:** Fresh environment mein `pip install agent-sink-guard` se 3 minute ke andar pehla sink reconciliation run ho.

### Week 6 (Days 38–44): Programmatic SEO Diagnostic Engine
- **Day 38–42 (10.0h):** Python script se 22+ high-intent static diagnostic pages generate karo jo specific developer errors ko target karein (e.g., LangGraph silent tool failure, CrewAI phantom write, OWASP Agentic Top 10, MCP CVEs).
- **Day 43 (2.0h):** Google Search Console mein sitemap submit karo aur Forensic Teardown Essay #1 finalize karo.
- **Day 44:** Mandatory Full Rest Day.
- **Week 6 DoD:** 22+ pages Search Console mein zero-404 ke sath submitted hon. *(15-Min Floor: Add 1 JSON error fixture).*

### Week 7 (Days 45–51): Self-Serve Pricing & Polar.sh Sandbox
- **Day 45–47 (6.0h):** Pricing Table lock karo:
  - **Free:** 2,500 verified events/mo
  - **Builder ($29/mo):** 50,000 events + Webhook alerts + CI Action
  - **Team ($79/mo):** 250,000 events + Multi-sink adapters + 90-day hash retention
  - **Compliance Pro ($199/mo):** 1M+ events + Signed Audit Export Packs (EU AI Act / SOC2 evidence)
- **Day 48–50 (6.0h):** [Polar.sh](http://polar.sh/) Sandbox connect karo; Cloudflare Worker webhook handler banao jo D1 API keys aur quotas automatically upgrade/downgrade kare.
- **Day 51:** Mandatory Full Rest Day.
- **Week 7 DoD:** Polar sandbox test checkout par card lagte hi API key quota automatically upgrade ho.

### Week 8 (Days 52–60): Pakistani Banking & Production Checkout KYC
- **Day 52–54 (6.0h):** Pakistani Islamic Bank Freelancer/Exporters Account aur FBR IRIS Active Taxpayer (NTN) profile verify karo.
- **Day 55–58 (8.0h):** Production organization activate karo (KYC verify karke apna Pakistani IBAN attach karo). Apify Store par 1 lightweight feeder Actor (`mcp-and-sink-verifier`) list karo.
- **Day 59 (2.0h):** End-to-end production checkout aur onboarding audit.
- **Day 60:** Mandatory Full Rest Day.
- **Phase 2 Exit Gate:** Polar production checkout live ho, zero-payload trust docs live hon, aur Week 9 launch assets ready hon.

---

## PHASE 3: DAYS 61–90 — THE 50/50 DISTRIBUTION FLYWHEEL & COMMERCIAL SETTLEMENT
*(Focus: 1 Week Distribution / 1 Week Product Refinement + Documented Export Settlement)*

### Week 9 (Days 61–67 — Distribution): Public Launch & Essay #1
- **Day 61 (2.0h):** Forensic Teardown Essay #1 (*"Why AI Agents Lie About Database Writes — And Why They Cannot Audit Themselves"*) publish karo.
- **Day 62 (2.5h):** Hacker News (Show HN ~6:00–8:00 PM PKT) aur [Dev.to](http://dev.to/) par interactive browser demo ke sath post karo.
- **Day 63–65 (6.0h):** 8 curated MCP, LangGraph, aur AI Engineering GitHub directories mein clean PRs submit karo; Apify verifier Actor live karo.
- **Day 66 (2.0h):** Inbound D1 telemetry, drop-off steps, aur GitHub issues monitor karo.
- **Day 67:** Mandatory Full Rest Day.
- **Week 9 DoD:** Show HN executed, 8 directory PRs submitted, aur D1 ledger mein real external developer events capture hon.

### Week 10 (Days 68–74 — Refinement): Friction Removal & Custom Domain
- **Day 68–69 (4.5h):** Week 9 telemetry dekh kar `v0.1.1` ship karo; decorators/adapters (`@guard_postgres_sink`, `@guard_webhook_sink`, LangGraph/Claude tool wrappers) add karo.
- **Day 70–71 (4.0h):** Cloudflare Registrar se at-cost clean domain (~$8–10/yr) bind karo aur Cloudflare Email Routing se `support@yourdomain.dev` active karo.
- **Day 72–73 (4.0h):** Search Console impressions dekh kar 10 naye programmatic diagnostic pages add karo.
- **Day 74:** Mandatory Full Rest Day.
- **Week 10 DoD:** Custom domain live, async email routing active, aur top SDK onboarding friction khatam.

### Week 11 (Days 75–81 — Distribution): Teardown #2 & Compliance Surge
- **Day 75–76 (4.5h):** Forensic Teardown Essay #2 (*"Anatomy of a Silent Agent Sink Failure & MCP Rug Pull"*) HN, Reddit, aur par publish karo.
- **Day 77–78 (4.5h):** Free interactive EU AI Act Article 12 Record-Keeping Readiness Checker + 3 objective comparison pages (vs. Raw LLM Tracing, vs. Manual DB Checks, Zero-Payload vs. Full-Log Observability) publish karo.
- **Day 79–80 (3.5h):** Apne bank ke Home Remittance / Export Desk ko written instruction ready rakho ke incoming software export payouts ko SBP Purpose Code 9186 / 9184 (Computer & IT Services Export) ke tehat book karein taake proper ePRC generate ho.
- **Day 81:** Mandatory Full Rest Day.
- **Week 11 DoD:** Essay #2 distributed, compliance checker live, aur bank export purpose code instructions ready.

### Week 12 (Days 82–90 — Refinement & Settlement): First Payout, PSEB Lock & Day-90 Gate
- **Day 82 (2.0h):** Se pehla international payout ($100+ threshold ya accumulated balance) apne Pakistani bank IBAN mein trigger karo.
- **Day 83 (2.5h):** Payout settle hone par bank se official ePRC nikalo aur PSEB Freelancer/Software Exporter Registration (Rs. 1,000/yr) complete karke Section 154A (0.25% Final Tax Regime) lock karo.
- **Day 84–86 (6.0h):** `v0.2.0` (Signed Compliance Export Pack PDF/JSON) release karo + secondary Merchant of Record (Paddle / Lemon Squeezy) backup application submit karo taake single-platform risk zero rahe.
- **Day 87–88 (4.0h):** (Completed Cut-Off Steps) Automated daily encrypted Cloudflare D1 backups (`wrangler d1 export` -> encrypted R2/GitHub artifact) test karo aur Day-90 Quantitative Scorecard compile karo:
  - Total PyPI downloads & active SDK installations
  - Weekly verified sink events in D1
  - Search Console indexed pages & organic clicks
  - Free-to-Paid conversion rate & Net MRR
- **Day 89 (2.0h):** 90-Day Decision Gate & Next-Quarter Capital Plan — Scorecard metrics ki base par decide karo ke Day 91–180 mein kis adapter/channel ko double-down karna hai, aur incoming net PKR/USD profits ke liye systematic Shariah-compliant investment allocation rule set karo.
- **Day 90:** Mandatory Full Rest Day.
- **Day-90 Master DoD:** Pehla international SaaS payment settled, official ePRC received, PSEB 0.25% tax regime active, automated encrypted D1 backups running, aur Day-90 Quantitative Scorecard ready.
