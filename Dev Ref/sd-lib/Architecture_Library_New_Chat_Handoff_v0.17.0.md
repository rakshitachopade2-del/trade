# Solo Founder Architecture Library — New AI Chat Handoff

**Handoff prepared:** 20 November 2026, Asia/Calcutta  
**Verified package:** `Architecture_Library_v0.17.0.zip`  
**Library release date:** 14 November 2026  
**Purpose:** Continue the founder’s architecture research and decision-support project without losing its goals, evidence, limitations, working agreements or next steps.

This document is written for the next AI assistant as well as the founder. It records what exists, what has actually been checked, what remains, and how to continue. It is not a new module, a refresh of every source, or a claim that a real application has been built or tested.

## 1. Read this first

**Give the new chat both this Markdown file and the current ZIP.** This handoff explains the project; the ZIP contains the actual records, source references, evaluation answers, evidence, tools and working documents. A summary cannot replace those files. Another chat does not automatically inherit the earlier chat’s attachments, workspace, accounts, memory or tools.

The current deliverable is a **file-based, evidence-backed architecture knowledge library and a repeatable research/application workflow**. It contains **17 bounded decision guides and 625 canonical records**. Its purpose is to help a solo founder make suitable, explainable architecture decisions and then verify those decisions in an actual product.

The local validation, indexing and export tools are automated. Research, comparison, semantic review and conceptual evaluation have been carried out with AI assistance. **There is no unattended architecture agent that researches the whole market, makes every business decision, deploys infrastructure or monitors a product.** Do not mistake work completed by an assistant during a session for a permanently running automation.

All 17 guides are marked `reviewed`, `source-reviewed` and `scenario-evaluated`. **None is marked `product-tested`.** A reviewed guide can have preserved partial evaluation answers and explicit limitations. Reviewed does not mean exhaustive, error-free or ready to deploy unchanged.

**Next proposed work:** a bounded eighteenth module on **identifiers and ordering: uniqueness, generation authority, sorting, exposure and evolution**. It has not been researched or completed. Start from the charter, not from a predetermined UUID, database or vendor recommendation.

This handoff task did not begin v0.18.0, change the canonical v0.17.0 package, rerun historical evaluations or refresh vendor research. The latest saved archive was retrieved and its identity checked for this handoff; the inventory and tooling were also inspected read-only.

## 2. Why the founder is building this

The founder is a solo developer with limited engineering experience, limited budget and competing demands from a job, business development, marketing, financing and product work. They expect to try more than one startup idea. They cannot depend on hiring a large architecture, security, cloud and operations team.

They use AI for coding and want comparable assistance with system design, cloud, DevOps and ongoing operations. Their concern is not merely obtaining a plausible diagram. They want the assistant to discover missing requirements, compare credible options, expose interactions, explain consequences, and verify the result sufficiently to avoid avoidable customer harm and operating burden.

The recurring failure they described was **prompt-sensitive advice**: a vague request, or the same idea framed differently, produced a different confident conclusion. Long conversations did not reliably reveal everything that mattered. A consensus score or several personas agreeing was also insufficient evidence. The library and workflow were chosen to make reasoning, scope, assumptions, sources and checks visible and reusable.

The intended outcome is greater justified confidence and less repetitive decision work. It is not a guarantee of zero mistakes, knowledge of every technology, replacement of every specialist, or big-company architecture for every small product. The founder accepts iteration and knows perfection is unattainable. Preserve that ambition while grounding confidence in actual evidence.

### Existing founder workflows: useful inputs, not inspected integrations

The founder reported having built or assembled:

- A debate-room application with different AI personas, rounds and a consensus display for business questions.
- A wireframe workflow that produces structured page and navigation information.
- A UI studio that combines selected visual references and design preferences.
- An SEO document and a Next.js starting template.
- A workflow using AI coding assistants.

These were described by the founder; their implementations and quality were not audited in this project. Do not claim this library is integrated with them. They can later supply product requirements, UI states, journeys, constraints and code for inspection.

Earlier conversations also concerned learning system design from a textbook and making chapter notes. That learning work is separate from this reusable engineering library. Do not claim the textbook PDF, earlier notes, Word documents or Notion pages are present or synchronized unless they are actually supplied and inspected.

## 3. Settled preferences and constraints

| Subject | Working agreement |
| --- | --- |
| Web | Next.js is the founder’s intended web framework. |
| Mobile | React Native is the intended mobile framework. |
| Server code | Python and Go are available backend choices. A product does not need both, or a separate backend, merely because they are listed. |
| Database, cloud, queues, cache and providers | Open decisions, selected for an actual product’s requirements. There is no universal provider or database choice. |
| Operating model | Prefer a system the founder can understand, afford, operate and recover. Maintenance effort and response burden belong in comparisons. |
| Scale | Future growth matters, but “it might become huge” alone does not justify distributed complexity now. Record ranges and change triggers. |
| AI cost | Prefer existing AI subscriptions and accessible files. A paid model-API orchestration system is not a prerequisite. |
| Accounts | Use approved accounts and access. Do not assume a personal GitHub, cloud or database account can be connected on the current device. |
| Routine work | AI should carry out authorized, reversible research and file work without repeatedly asking the founder to choose every implementation detail. |
| Consequential decisions | Obtain real business priorities, necessary access and applicable authorization rather than inventing customer promises, spending or production permissions. |
| Communication | Explain concrete outcomes and limits in plain language. Keep updates concise; the founder has explicitly permitted depth in durable handoffs. |
| Progress | Preserve actual evidence and unfinished work. Do not turn document volume, agreement, pass counts or release numbers into a safety score. |

Next.js and React Native are frameworks, not literal programming languages. The stack preference is a constraint on useful guidance, not evidence that a particular runtime, hosting plan or deployment is already selected.

No actual startup brief, product repository, cloud deployment, measured workload, numeric operating budget or customer service commitment has been provided to this library project. Generic work can continue; product-specific decisions remain conditional until the relevant inputs exist.

## 4. What was chosen to store the knowledge, and why

The canonical knowledge lives in small Markdown records with structured metadata, stable IDs and typed relationships. This makes it inspectable by both people and AI assistants, portable across chats and coding tools, and maintainable without operating another service.

There is **no current requirement for a database, graph database, frontend application, Notion synchronization or model-API backend**. Relationships and backlinks already give a simple navigable structure. If repeated, observed navigation or editing problems justify a viewer later, build it over the existing data and preserve one authoritative write path. Do not create multiple independently editable copies that drift.

Local Git history was used in the original working environment. The portable ZIP excludes `.git`; it is a release snapshot, not a clone with commit objects. An approved private remote may be added later when needed and authorized. No remote, backup synchronization or account integration is configured by the archive itself.

Word documents, Notion pages, generated indexes and future UIs can be reading surfaces or exports. They are not automatically the authoritative knowledge store. For this project, edit canonical records and regenerate derivatives.

### Folder map

All paths below are relative to the extracted `architecture-library/` directory.

| Path | Meaning |
| --- | --- |
| `AGENTS.md` | Working agreement for assistants. Read before editing. |
| `README.md` | Entry point and current release summary. |
| `library.json` | Library identity and release metadata. |
| `CHANGELOG.md` | Release history. |
| `docs/context-and-decisions.md` | Founder context, decisions and project boundaries. |
| `docs/checkpoint.md` | Current state, evaluation limitations and continuation point. |
| `docs/research-protocol.md` | Rules for earning and maintaining reusable claims. |
| `docs/project-workflow.md` | Applying the library to a real product. |
| `docs/coverage-map.md` | Researched, partial, planned, unresearched and excluded scope. |
| `records/` | Canonical sources, claims, charters, guides and reviews; schema also supports requirements and decisions. |
| `templates/` | Product contracts, verification plans and reusable record starting points. Blank or generic worksheets are not executed tests. |
| `evaluations/` | Cases, frozen inputs, actual first answers, capture artifacts, rubrics and judgments. |
| `evidence/` and `reviews/` | Supporting snapshots, experiments, integrity checks and review findings. |
| `schemas/`, `tools/`, `tests/` | Record contract, local tooling and tooling tests. |
| `generated/` and `exports/` | Replaceable derived views and context packs. |

### Canonical record contract

Records are UTF-8 Markdown with a **JSON object between `---` delimiter lines**. This is deliberately restricted; do not substitute arbitrary YAML syntax.

Required metadata fields are `id`, `kind`, `title`, `version`, `status`, `updated` and `links`. Kinds include `guide`, `claim`, `source`, `charter`, `review`, `requirement` and `decision`. Statuses are `draft`, `reviewed` and `retired`. Custom metadata must begin with `x_`; misspelled standard fields fail validation.

Claim evidence is classified as:

| Type | Meaning and support |
| --- | --- |
| `documented` | A precisely scoped statement supported by an identified source section. |
| `measured` | An actual observation with procedure, environment, inputs and retained results. |
| `inference` | Reasoning from supported premises, with conditions and counterexamples. |
| `assumption` | A declared provisional input, consequence if false and validation/replacement trigger. |

Source records require HTTP(S) URL and access date; content review must still verify exact support, versions, locators and scope. Store source lineage: several pages repeating one claim do not constitute independent evidence. Declared evidence must exist inside the permitted evidence directories. Source-reviewed guides require an appropriate linked reviewed review record.

Evidence levels describe different achievements: `source-reviewed`, `scenario-evaluated`, `product-tested`. One never implies the next. Metadata validity cannot establish factual truth, sufficient scope, source freshness, a completed experiment or product correctness. Read `schemas/README.md` before changing records.

## 5. Current verified release and progress

The current release is **v0.17.0**, dated **14 November 2026**. It contains:

| Canonical record kind | Count |
| --- | ---: |
| Guides | 17 |
| Charters | 17 |
| Reviews | 17 |
| Claims | 281 |
| Sources | 293 |
| **Total** | **625** |

There are 17 bounded areas, not 17 exhaustively solved fields of software engineering. The coverage map continues to mark broad domains as partial where only a slice has been researched.

Treat any earlier overall progress percentage as a **rough planning estimate**, not a measured completion score. There is no frozen, weighted denominator that establishes an exact percentage. Do not repeat an estimate as an audited project metric, infer a fixed number of modules remaining, or present it as a correctness/security percentage. Use delivered capabilities and explicit backlog instead. For a real percentage later, agree on a bounded milestone list and acceptance conditions first.

The practical state is: **the reusable foundation and 17 researched modules exist; broad coverage, product application and operational verification remain unfinished.** This is substantial completed work, but not a finished all-purpose architecture system.

### Guide inventory

Each ID below names a file at `records/guides/<ID>.md`.

| Release | Guide ID | Supported decision area |
| --- | --- | --- |
| v0.1.0 | `guide-browser-updates` | Updates to authenticated open browser pages; refresh, polling, long polling, SSE, WebSocket and delivery contracts. |
| v0.2.0 | `guide-identity-tenancy` | Application access policy, identity mapping, tenant boundaries, session/token and revocation decisions. |
| v0.3.0 | `guide-state-retries` | State authority, transaction/concurrency boundaries, command identity, retries, publication and uncertain outcomes. |
| v0.4.0 | `guide-storage-choice` | Conditional data-model/storage shortlist, queries, indexes, pagination, lifecycle and migration/recovery gates. |
| v0.5.0 | `guide-release-safety` | Release approach, CI/environment boundaries, mixed-version compatibility and recovery. |
| v0.6.0 | `guide-observability-response` | Customer-outcome signals, diagnostics, actionable alerts, feasible response and recovery evidence. |
| v0.7.0 | `guide-capacity-cost` | Workload ranges, bottlenecks, scaling, total cost, spending controls and load-evidence planning. |
| v0.8.0 | `guide-worker-operations` | Durable jobs, leases, stale attempts, retry/redrive, scheduling, cancellation, delayed authority and recovery. |
| v0.9.0 | `guide-file-lifecycle` | Upload admission, private staging, exact-byte approval, publication, access, deletion and restore. |
| v0.10.0 | `guide-cache-delivery` | Cache eligibility, representation keys, freshness/coherence, invalidation, private delivery and bounded recovery. |
| v0.11.0 | `guide-external-integrations` | External account/authority binding, authentication, ambiguous effects, durable receipt, reconciliation and lifecycle. |
| v0.12.0 | `guide-backup-recovery` | Recovery objectives, retained state, coherent recovery points, current intent, external effects, cutover and drills. |
| v0.13.0 | `guide-service-boundaries` | Module, execution, deployment, trust and data boundaries; extraction, return, retirement and operating burden. |
| v0.14.0 | `guide-dependency-maintenance` | Dependency inventory, adoption/update, build authority, artifact evidence and vulnerability/compromise recovery. |
| v0.15.0 | `guide-api-contracts` | HTTP operation contracts, validation versus authority, errors, unknown outcomes, pagination and consumer-aware change. |
| v0.16.0 | `guide-admission-control` | Trusted caller scope, rate/burst/quota/concurrency, authority/fallback, pending work, overload and safe recovery. |
| v0.17.0 | `guide-secrets-configuration` | Classification/storage, environment/bootstrap authority, disclosure, delivery/adoption, rotation/revocation and recovery. |

## 6. What the evaluations actually established

The scenarios tested whether guidance supported adequate reasoning in specific fictional cases. They did not deploy applications or prove general answer reliability. Preserve both original and targeted outcomes. Do not silently replace an initial partial with a corrected answer or add totals across different suites as though they formed a product reliability rate.

The detailed history is in `evaluations/README.md` for the browser pilot and `evaluations/<topic>-README.md` for later topics. Topic names are `identity`, `state`, `storage`, `release`, `observability`, `capacity`, `worker`, `files`, `cache`, `integrations`, `recovery`, `boundaries`, `dependencies`, `api`, `admission` and `secrets`.

### Initial outcomes and preserved follow-up findings

Counts are **pass / partial / fail cases** under each suite’s own rubric. They are historical, not new runs performed for this handoff.

| Module | Initial cases | Correction or remaining limitation |
| --- | --- | --- |
| Browser updates | 10 / 0 / 0 | Authentication ambiguity and cost-population clarity were corrected. RT-08 targeted answer passed; other nine were not rerun. Ten cases, eleven saved answers. The initial pilot and targeted answer shared evaluator history. |
| Identity/tenancy | 11 / 1 / 0 | ID-06 initially omitted trusted provenance for queued user/tenant values. Guidance clarified authenticated derivation, protected propagation and worker verification. Fresh targeted ID-06 passed; original partial and reviewer disagreement remain. |
| State/retries | 12 / 0 / 0 | Content review still found projection/deletion/disclosure and evidence-typing gaps. Targeted ST-10/ST-11 passed after corrections, but their originals already passed; no measured improvement follows. Other ten not rerun. |
| Storage | 10 / 2 / 0 | Source/claim precision and reopening/result-retention obligations were improved. Targeted DS-11 passed. **DS-06 remained partial on time-bucket query fan-out, merge work and pagination**, despite fixing the reopening trigger. |
| Release safety | 9 / 1 / 0 | **RL-04 remains partial:** concrete secret/role boundaries, exact tested artifact, exclusive execution owner/target mutation and retained observations. No answer rerun. |
| Observability | 9 / 1 / 0 | Source precision and transport/retained-copy protection were clarified. Fresh targeted OB-06 passed all five criteria. Original omission remains visible; other nine not rerun. |
| Capacity/cost | 8 / 2 / 0 | **CP-03:** quota/provisioning lead time. **CP-09:** distinct offered/admitted/completed demand, ready capacity/routing, enforced-limit/rejection checks and retained results. No canonical correction or answer rerun. |
| Workers | 6 / 4 / 0 | **JO03-e:** commit/publication/completion-before-ack windows. **JO06-e:** heartbeat loss, safe provider-test bounds and mock-transfer limits. **JO09-e:** operating/cost comparisons of compatible readers, separate fleets and migration overlap. **JO10-e:** legacy download links, safe fixtures and retained outcomes. |
| Files | 7 / 3 / 0 | One source-only cache-semantics clarification; no answer rerun. **FL01-e:** retained observations. **FL03-e:** maximum-size interrupted resume and retained results. **FL06-e:** failed-cleanup verification. |
| Cache | 8 / 2 / 0 | Locator-only correction; no decision change or rerun. **CC07-d:** work counts, miss/duplicate-refresh rates and measured memory/eviction. **CC10-d:** named owner for lost purge, obsolete outputs and old-snapshot recovery. |
| Integrations | 9 / 1 / 0 | Source title/heading narrowed only. **EX05-C3:** direct versus queued comparison. **EX08-C4:** visible disconnect/reauthorization flow. **EX08-C5:** public-bundle/telemetry leakage checks. Microsoft Graph empty-page/continuation ambiguity remains selected-adapter work. This suite’s rule allowed EX05 to pass with one noncritical partial; total criteria were 47 pass / 3 partial. Do not rewrite that history to match later rules. |
| Recovery | 8 / 2 / 0 | Recovery-unit/reference mapping and quantity fields were clarified. Targeted **RC04 remained partial:** volume named, explicit change/arrival-rate elicitation still missing. **RC07-C5:** ongoing retention/cost trade-offs and concrete reopening condition. AWS restore scheduling and S3 suspended null-version documentation conflicts remain scoped. |
| Boundaries | 10 / 0 / 0 | No material omission under the fifty frozen criteria in this sample. This is not exhaustive coverage. The Parnas paper reproduction used a third-party host corroborated by publisher metadata; textual identity with a direct publisher copy was not established. |
| Dependencies | 9 / 1 / 0 | Inherited-guide links and positive/negative verifier pairing improved. Initial **DP09-C4** omitted known-good acceptance. Targeted DP09 supplied it but omitted untrusted-build privileged-access denial; the case stayed partial. The noncritical criterion was **failed**, for different sub-obligations, not simply partial. Initial DP04 structural hash-constant defect and finalizer refusal remain preserved. |
| API contracts | 6 / 4 / 0 | CR-01 clarified that `202` confirms acceptance, not completion; one of forty frozen inputs changed in prose, without rerun. Five partial criteria remain: **AP05-C3** encoding; **AP06-C5** pending/status and throttle/transient fixtures; **AP07-C4** private-cache current authority; **AP07-C5** terminal-page fixture; **AP10-C5** valid-precondition success paired with missing/stale rejection. |
| Admission | 6 / 4 / 0 | **AD02:** concurrent two-replica combined allowance. **AD07:** legitimate multi-credential positive fixture and offered/admitted/rejected/completed observations. **AD08:** exhausted regional allocation while a peer has credits, with retained partition/scaling/recovery results. **AD10:** abandoned-upload cleanup, invalidation, outstanding work and reservation release. Equivalent paraphrases selected different defaults; recommendation stability was not demonstrated. |
| Secrets/configuration | 9 / 1 / 0 | **SE03-C4:** rollback/forward recovery after issuer revocation was not explicit under a hard adoption deadline. Do not restore revoked or compromised credentials to recover availability; verify new-authority success and old-authority rejection at the actual consumer/verifier. No body correction or answer rerun. |

A recurring lesson is that an answer can be fluent, read the relevant guide and still omit a required contract field. The guide, worksheet and phrase “test this” do not supply a fixture, owner, expected outcome or retained observed result. Review the actual output, not merely whether it mentions the right topic.

### Historical experiments and their limits

| Experiment | Actual retained evidence | Does not establish |
| --- | --- | --- |
| v0.3 state mechanism | Local SQLite: 26/26 assertions in each of two runs, including independent reproduction; negative control produced duplicates. | Real network/power loss, provider effects, PostgreSQL concurrency, failover or product correctness. |
| v0.4 query mechanism | Local SQLite: 20/20 assertions in each of two runs across four cases; ties, unchanged-data composite pagination, query-plan change and sequential-mutation anomalies. | Speed, capacity, production concurrency, authorization, a snapshot solution, migration or recovery. |
| v0.5 compatibility fixture | Four expected case outcomes in original and independent reproduction; seventeen sequential application subprocesses. | Concurrent traffic, real deployment, native lifecycle or production restore. |
| v0.7 cost/capacity arithmetic | Twelve hypothetical expected-value checks, three rejected shortcuts, independent reproduction and separate matching of twenty-seven values/displays plus sensitivity subtotal. | A real forecast, benchmark, vendor price, bill or enforced spending ceiling. |

Other proposed product tests and worksheets remain unexecuted until applied to a selected product. Do not add a runtime experiment merely for the appearance of thoroughness; run one when it can resolve a consequential uncertainty in the available environment.

### Latest module: exact v0.17 evidence

- 21 source records cover 31 primary-documentation URLs; URL count is not a count of independent authorities.
- Author inputs were 21 sources, 16 inference claims, one charter, one guide and two worksheets: 41 inputs. The acceptance review is a separate canonical record.
- Ten first answers were 681–730 words. Each case had 20 required inputs: 16 claims, guide, charter and two worksheets. Sources and five older guides were optional; none was selected in these ten answers.
- All 46 permitted initial raw input identities were checked at closure. There were 50 bounded displays; input counts and display counts measure different things.
- Results: 9 pass, 1 partial, 0 fail cases; 49/50 criteria passed, one partial; all 20 critical criteria passed. SE03-C4 remains open as described above.
- The equivalent paraphrase pair chose the same baseline in this sample. That does not repair the earlier admission inconsistency or prove general stability.
- All 41 accepted author-input bodies remained unchanged. Metadata promotion and evidence linkage did not constitute a new prose evaluation.
- SA-01 added `review_after: 2026-12-14` to seven `source-secrets-store-*` source records. These are secret-storage sources, not seven records from the v0.4 database module.
- No real secret, issuer, configuration deployment, client build, rotation or recovery was tested.
- The release records report 19 successful validation/index/export commands, 2,830 root integrity checks and 2,182 protected prior files preserved. Mechanical counts are not security or reliability scores.
- Core CLI, schema and tests did not change in this release. Historical unit-test results were not represented as newly executed tests.

Useful latest paths: `evaluations/secrets-README.md`, `evaluations/results/secrets-v0.17.0/final-review.json`, `evaluations/results/secrets-v0.17.0/run-manifest.json`, `evidence/v0.17.0/release-integrity.json`, `evidence/v0.17.0/release-validation.md`, `evidence/v0.17.0/experiment-assessment.md`, and `reviews/v0.17.0/handoff-review.md`.

## 7. What is automated, AI-assisted, and not built

| Capability | Actual status |
| --- | --- |
| Record validation | Built: schema, metadata, IDs, dates, cross-record references, source/review relationships and declared evidence-path checks. |
| Index/backlinks | Built: derived `generated/index.json` with content, hashes, warnings and backlinks. |
| Context exports | Built: selected IDs, declared dependency/review closure, source references, full declared UTF-8 evidence and explicitly chosen context files. |
| Scenario capture/integrity | Historical run-local helpers and receipts exist. They capture identities/first outputs and check structure; they do not decide whether architecture advice is correct. |
| Research, alternatives, guides and source review | AI-assisted work has been performed across 17 bounded modules, with retained findings and limits. It is not an unattended source-monitoring service. |
| Semantic scenario evaluation | Actual answers and judgments exist. Grading is AI/human-directed semantic work, not a keyword checker or automatically reliable oracle. |
| Packaging and preservation checks | Performed for releases with retained evidence. No always-running release pipeline is configured by the ZIP. |
| Automatic source refresh | Not built. Review dates warn; they do not browse, update or approve content. |
| Automatic product architecture selection | Not built. Applying a guide requires product constraints, evidence and explicit decisions. |
| Infrastructure provisioning / CI/CD / production monitoring | Not implemented for a real product. Relevant guidance and worksheets exist. |
| Comprehensive coding standards and code-review engine | Proposed, not completed as an exhaustive reusable rule catalog or automated reviewer. |
| Viewer / database / graph database / Notion sync | Not built and not required for the current file workflow. |
| Subscription integration or paid API orchestrator | Not built. Files can be used by assistants that actually have access; no arbitrary session attachment is implied. |

The latest `capture.py`, `record_response.py` and `finalize_structure.py` under `evaluations/results/secrets-v0.17.0/` are tied to that run’s cases, freezes and paths. The capture code has fixed assumptions, including 20 required inputs and 16 secrets claims. It is **not a generic agent launcher**. Agents were launched through session collaboration capabilities. Do not rerun old exclusive-write captures over accepted evidence or treat those helpers as a ready-made v0.18 pipeline.

## 8. Commands and practical access limits

The main tooling uses **Python 3.10+ and the standard library**. It requires no model API key or third-party package. It makes no network requests and does not execute code from records. The optional historical SQLite experiments require Python 3.12+ and their own documented procedures.

From an extracted working copy, the normal commands are:

```bash
python3 tools/library.py validate
python3 tools/library.py index
python3 tools/library.py export --ids guide-secrets-configuration --checkpoint docs/checkpoint.md --product-context docs/context-and-decisions.md --output exports/secrets-context.md
```

Tooling tests, when appropriate for a tooling change or a new environment baseline:

```bash
python3 -m unittest discover -s tests -v
```

To reproduce the release’s historical validation date:

```bash
python3 tools/library.py validate --as-of 2026-11-14
```

For new work use the actual current date, not a pinned old date that conceals due-review warnings. A successful historical-date validation is not a new source review.

All three CLI commands accept `--root PATH` and `--as-of YYYY-MM-DD`. Index and export accept `--output`; export requires one or more IDs through `--ids`, and optionally `--checkpoint` and `--product-context`. Outputs must stay inside the intended `generated/` or `exports/` directory. Writes use atomic replacement and reject symlink outputs. Read `--help` if the local implementation changes; do not invent flags.

The displayed product-context example supplies **founder/library context, not an actual product brief**. A product needs its own non-secret context identifying the inspected product revision and unresolved requirements. Authoritative product records belong with that product.

### Exports can be much larger than a chat can use

Exports traverse all outgoing typed relationships, source references and incoming `review-of` links, and include declared UTF-8 evidence. They do not automatically include every ordinary Markdown hyperlink, methodology file or unseen repository. Every export first validates the library, so an invalid unrelated record can block it.

There are no `--max-depth`, token-budget, no-evidence, no-dependencies or automatic-redaction flags. Binary declared evidence causes an actionable error; it is not silently omitted. Context files are included in full. The tool is not a secret detector.

The v0.17 secrets export is **18,375,159 bytes and 544 records**; it is a closure, not all 625 records. Earlier exports range from approximately 200 KB to many megabytes. Do not paste every export into one prompt and assume the model read it. Use the full ZIP for library maintenance, inspect needed files in bounded complete reads, or select a narrower claim-level export and explicitly name omitted scope. Never silently truncate evidence and call the resulting pack complete.

Hashes establish byte identity. They are not digital signatures, proof of understanding or a replacement for source/content review.

## 9. Bootstrap instructions for the next assistant

1. Confirm that both the handoff and ZIP are accessible. If the ZIP is missing or unreadable, request the actual attachment or an available supported connection. Do not reconstruct 625 records from this summary or claim to have inspected them.
2. Extract into a new working directory, checking archive paths before extraction. Preserve the received ZIP and existing evidence. Historical absolute workspace paths and agent handles are not portable dependencies.
3. Read `AGENTS.md`, `README.md`, `library.json`, `docs/context-and-decisions.md` and `docs/checkpoint.md`. Confirm the version. If a later verified release is supplied, reconcile its changes rather than blindly applying this v0.17 snapshot.
4. Read `docs/research-protocol.md` and `docs/coverage-map.md` before extending research. Read `docs/project-workflow.md` before applying guidance to a product. Read `schemas/README.md` before editing records.
5. Check the working environment and relevant files. Run structural validation if possible; record actual output, date and warnings. Do not rerun every old experiment merely to prove the package exists.
6. State a short, accurate resume point: the current release, next bounded task, relevant preserved residuals and any actual tool/access limitation. Do not restart the whole debate about whether to build a database or frontend.
7. If the founder says to continue generic work, begin the identifiers/ordering charter. If they instead supply a real product, apply the hybrid product workflow in Section 13; record any resulting priority change.
8. Carry the chosen bounded task through its meaningful review/checkpoint or explicitly named blocker. Do not repeatedly stop at a plan or ask permission for already authorized routine research.

### If capabilities differ in the new chat

| Missing capability | Honest continuation |
| --- | --- |
| File access | Obtain actual attachments or supported access. A file ID, link or old path alone does not grant another assistant access. |
| Shell/Python | Read and draft if files are available; mark validation/tests **not run**. Do not fabricate command results. |
| Browsing | Use dated existing support within its scope. Mark decisive new claims unresearched or unrefreshed; do not call them current verified facts. |
| Independent agents | Use a separate fresh chat/reviewer where available, or leave independent review pending. Same-context self-review is not independent evidence. |
| Product credentials/environment | Continue safe preparation and define exact needed access/fixtures. Product execution remains pending. |
| Paid API | Nothing in the current workflow requires one. Do not invent an API dependency to replace missing session capabilities. |

## 10. The bounded research workflow to preserve

This section summarizes the working process; the protocol and each run’s retained evidence remain authoritative. The exact filenames and historical capture implementation may change. Preserve the evidence principles instead of mechanically copying a run-specific script.

### A. Frame the decision and discover the missing scope

Write the charter as a user need, not a chosen technology. Specify intended readers/environments, outcomes, unacceptable failures, hard constraints, preferences, assumptions, unknowns, interactions, exclusions and completion evidence.

Discover through three separate routes: user outcomes; technical mechanisms; external architecture/security/development/operations references. Reconcile them into the coverage map. An overview of a framework is a discovery aid, not proof that every control was assessed.

Include the simplest credible baseline, keeping the current approach or adding nothing where viable. Compare one or two meaningful alternatives first; expand only when a constraint warrants it. Unknowns capable of reversing a choice prevent an unconditional recommendation.

### B. Freeze independent expectations before exposing conclusions

Give an independent reviewer the charter and scope boundaries before the author’s conclusion. Have the reviewer record likely alternatives, decisive unknowns and failure cases. Freeze the evaluation expectations and cases before exposing them to the author’s finalized guidance.

Recent suites use ten cases, five criteria per case, exactly two critical criteria and 550–750-word answer targets. Those are current procedural choices, not universal quality constants. Historical suites have different rules; preserve them as recorded.

Cases should include equivalent paraphrases; a materially changed hard requirement; missing decisive information; a simple case and a demanding case; failure and cross-feature interactions; and at least one case withheld from the author until the guidance is ready. Grade constraints and reasoning, not loyalty to a preferred vendor name.

### C. Research and compare with evidence

Inspect primary sources for material claims: standards, original papers, official documentation, provider terms/pricing when applicable and actual experiment output. Record source date/version separately from access date, exact section, scope, lineage and a short supporting passage or faithful paraphrase. A reachable URL is not a checked claim.

Separate documented facts, measurements, inferences and assumptions. Investigate conflicting sources by version, environment and terminology; resolve or narrow the claim. Do not select only the source that agrees with the initial answer.

Apply hard constraints before preferences. Compare eligible options on customer outcomes, failure/recovery, implementation and operating effort, reversibility, portability and total cost. State recommendation conditions, counterexamples and what would reverse the decision. Numeric costs require a dated usage model, region/plan/currency, inclusions/exclusions and ranges. Performance requires workload and environment. Avoid unsupported numeric rankings.

### D. Write conditional guidance and freeze the actual inputs

Create sources, claims, charter, guide and applicable worksheets with stable IDs and typed relationships. Link the premises needed for cross-feature reasoning. Preserve fields that cannot yet be filled as explicit unknowns with owner and next check.

Freeze the exact raw inputs before current evaluation cases are exposed. For records introduced from v0.3 onward, body identity is the raw UTF-8 bytes after the closing front-matter delimiter, preserving the remaining bytes: `raw.split(b"\n---\n", 1)[1]`. Preserve earlier modules’ original conventions. Metadata promotion does not imply a new body evaluation.

Independent source/content review checks support, missing alternatives, incorrect guarantees, hidden costs, founder operating burden and interactions. It is separate from scenario grading: passing cases can coexist with a real content defect.

### E. Capture actual first answers without contaminating them

Use a fresh answering history for each case where available. Give explicit allowed paths and consistent length instructions. Do not expose current rubrics, other cases’ answers, grades or corrective feedback. Complete truncated permitted reads before preparing the first answer, or record exactly what was unavailable.

Capture the first output immutably, separately preserve the coordinator’s actual received final message where the run method requires it, and record real launch settings and lineage. Log relevant permitted/optional reads, exact input identities and operational failures. Do not infer model diversity from multiple agents or fresh contexts.

Shared-filesystem read restrictions were procedural; they were not an operating-system sandbox or an audit of attention. The evaluation did not establish a no-guide baseline, repeated-sampling reliability, causal improvement or token-cost advantage.

Important prior lesson: admission coordinator-start metadata was copied incorrectly as `all` when actual launch used `none`. Original and corrected derived reports were preserved, with first answers unchanged. Future provenance must come from actual launch events, not a copied template.

### F. Grade, reconcile and preserve failures

Use the frozen rubric for semantic review. In the recent strict suites, all five criteria must pass for a case pass; a failed critical criterion makes a case fail; other incompleteness produces partial. Do not retroactively impose that rule on the integrations suite or earlier history.

The author/root may add a separate pregrade reading before seeing the corresponding independent grade. Preserve actual timing and exposure; do not call this a blinded third-party study. Resolve disagreements with exact obligations and evidence.

For each material finding, correct the content, add support, narrow the scope or identify a blocker. Keep initial research, one independent review and one correction pass as the working budget. Reopen for material new/unresolved evidence, not to run until every score looks perfect. Targeted reruns must have a reason, new frozen inputs where applicable and retained original results.

### G. Experiment only where it can answer the question

If a consequential uncertainty cannot be settled adequately from documentation and the available environment can test it, run the smallest useful experiment. Record exact environment, versions, fixtures, procedure, expected/observed results and limits. Separate mocks, local mechanisms, calculations, live integrations and product tests.

If the uncertainty depends on an unselected provider or real product, make it an explicit product verification obligation. A simulated result must not be promoted into a deployment guarantee.

### H. Accept the bounded scope and publish a truthful checkpoint

Acceptance requires charter questions answered/bounded/excluded with reasons; credible alternatives; traceable support; conditional recommendations and reversal triggers; resolved or explicitly blocking review findings; actual applicable structural/scenario checks; and visible experiment/product gaps.

Update record metadata honestly and preserve snapshots, original answers, judgments and corrections. Update current context, checkpoint, coverage map and release history. Regenerate index/exports and run appropriate checks. Core tooling tests need a reason to rerun; unchanged historical results must remain labeled historical.

Have an independent handoff review inspect preservation, identities, accepted-body changes, evidence links, derived exports and declared limitations. Package a portable release and verify archive integrity, expected members, extracted hashes and structural validity. Commit local work if appropriate; persistent delivery is a separate action from printing a link.

**Stop after one bounded, accepted module or a useful draft with named blockers.** Do not turn one “go ahead” into an endless technology catalog. Report the result, residuals and next proposed scope.

## 11. What AI can continue without more founder decisions

Within the approved generic library project, an assistant can:

- Open the next bounded charter and inspect inherited premises.
- Discover missing questions and compare mechanisms conditionally.
- Research primary sources, record dates/scope and resolve source conflicts.
- Write claims, guides, worksheets and applicability conditions.
- Arrange independent review and scenario capture where tools allow.
- Run justified local mechanism checks and structural tooling.
- Preserve findings, package the result and update the checkpoint/backlog.
- Propose future research based on risk, interaction gaps and actual product demand.

These tasks are **AI-executable during a session**, not all continuously automated. They do not require the founder to pick a database before a generic comparison can be written. Conversely, the assistant must not invent a startup’s business promises just to finish a recommendation.

### Inputs or actions still requiring the founder or a real product

| Needed input/action | Why it cannot be substituted by generic research |
| --- | --- |
| Product idea, users, critical journeys, feature priority and scope | Determines which capabilities matter and which complexity is unnecessary. |
| Budget and willingness to pay for availability, latency or convenience | Establishes the actual trade-off; no numeric budget has been supplied. |
| Tolerable data loss, downtime, delay, duplication and customer harm | Defines product promises and recovery priorities. |
| Data sensitivity, geography and actual legal/contractual commitments | Determines applicable controls and external expertise needs without inventing them. |
| Repository, current configuration and deployment access | Needed to distinguish observed behavior from intended behavior. |
| Approved accounts and selected-provider details | Needed for exact pricing/limits, setup and runtime checks. |
| Material spending, external disclosure or production/irreversible changes | Generic library authorization is not blanket authorization for these actions. |
| Real telemetry, incidents, usage and customer feedback | Needed to validate assumptions and trigger architecture changes. |
| Operational ownership | Someone must receive actionable alerts, maintain access and carry out recovery. AI guidance alone does not provide an on-call service. |

Ask only questions that materially change the decision or unblock necessary access. Use explicit assumptions/ranges for reversible early planning. Name the missing decision and its consequence instead of repeatedly asking whether to continue routine work.

## 12. Immediate next module and wider backlog

### Proposed v0.18: identifiers and ordering

This is the next recommended charter, **not a completed design or researched recommendation**. The starting question is how to choose an identifier strategy appropriate to identity scope, creation authority, ordering needs, exposure, storage and evolution for a solo-operated product.

Proposed discovery checklist:

- What is identified, for how long, across which tenants/systems, and with what non-reuse requirement?
- Is the need uniqueness, approximate creation-time sorting, strict sequence, commit order, causal order or business order? Do not assume these are interchangeable.
- Where may IDs be generated: one database, multiple processes, multiple regions, clients or disconnected mobile devices?
- Which credible approaches should be compared, including database-generated values and decentralized identifiers? Research actual variants and guarantees before recommending them.
- What happens under retries, collisions, clock changes, concurrent generators, restore, import and migration?
- What must remain stable across API, database, logs, events and offline synchronization?
- What representation constraints exist across JavaScript/Next.js/React Native, Go, Python and storage? Inspect integer precision and serialization where relevant.
- How do index/storage costs, cursor semantics, exposure/guessability and access control interact? An identifier format is not authorization.
- What measurements or product checks would actually distinguish eligible options, and what would reverse the choice?

Use related state/storage/API/identity guidance as premises, not as proof that an identifier comparison already exists. Freeze independent cases before finalizing the guide. Finish with a scoped decision guide, traceable claims, review, actual evaluation and checkpoint—or a bounded draft with explicit blockers. Do not invent a mandatory record count or imitate v0.17’s hardcoded capture inputs.

### Visible remaining coverage

The current coverage map is the authoritative backlog. These areas are not completed modules:

| Current status | Areas |
| --- | --- |
| Planned | Product scope/promises formalization beyond the workflow template; identifiers/ordering; money/scarce-resource workflows; privacy/data lifecycle; client experience. |
| Not researched | Mobile background/offline/synchronization; notifications; search; multi-user collaboration; AI-dependent features. |
| Follow-up depth within partial domains | Full authentication/login/recovery/MFA and identity-provider selection; full OAuth implementation; specialized storage; concrete cache/worker/provider behavior; remote URL imports/SSRF and media pipelines; distributed enforcement; actual secrets/runtime implementations. |
| Concrete product work | Provider/plan selection and pricing; codebase inspection; architecture decisions; implementation; deployment; monitoring; restore and incident drills. |
| Proposed reusable tooling/rules | Applicability-based coding standards/review rules; useful source-refresh support; a viewer only if real navigation/editing friction warrants it. |

Other explicit limits include comprehensive fraud/DDoS protection; exact ledger/permit protocols; verified bill ceilings; cryptographic design; real dependency scans/builds/compromise recovery; real migration/backup/current-intent checks; specialized regulated, safety-critical, hard-real-time and large multi-region systems.

The protocol consulted overview discovery material from AWS Well-Architected, OWASP ASVS, NIST SSDF and Google SRE. It did **not** complete a detailed versioned mapping of every control or establish certification/compliance. Provider catalogs, prices, residency and guarantees remain decision-specific research.

Do not research the entire market before applying anything. Prioritize the next bounded module and, when a real product becomes available, the gaps that could materially change that product’s decisions. Record new gaps instead of claiming complete coverage.

## 13. How to apply this to a real product

The agreed approach is a **hybrid**: top-down product direction and shared foundations, small end-to-end implementation slices, and bottom-up evidence from code, tests and operation. It is neither “code everything then redesign” nor “freeze the entire future architecture before coding.”

### Two valid entry paths

**New product:** start from idea, users, journeys, UI/wireframes and business constraints. Record uncertain workload as ranges. Decide shared foundations and the architecture needed for the first useful slice before broad implementation.

**Existing product:** begin with read-only repository/configuration/test/deployment discovery and narrow urgent-risk triage. Record what exists and what cannot be verified. Choose a target design before broad restructuring; use incremental changes with migration and return paths. AI-written code is not evidence of correctness, and an initial review does not authorize a wholesale rewrite.

### Product stages and their outputs

| Stage | Required output |
| --- | --- |
| 1. Product brief | Users, journeys, requirements with IDs, priorities, constraints, unknowns, assumptions, non-goals and first slice. |
| 2. Shared foundations | State ownership, identity/tenancy, permissions, trust boundaries, invariants and contracts. |
| 3. Architecture decisions | Applicable guide versions, refreshed decisive facts, eligible alternatives, operating burden, conditional choice and reversal triggers. |
| 4. Slice specification | One complete journey, interfaces/data changes, UI states, failure behavior, applicable coding rules and meaningful checks. |
| 5. Implementation | Small reviewable code/config changes, diagnostics and required migrations; recorded departures from design. |
| 6. Verification | Actual functional, integration, authorization, failure, recovery and performance results where relevant, tied to revision/environment. |
| 7. Release readiness | Observability, deployment, secrets/configuration, recovery/rollback, unresolved risks and applicable authorization. |
| 8. Operation and learning | User outcomes, costs, incidents and bottlenecks; evidence-based next changes and updated decisions/checkpoint. |

Revisit earlier decisions when evidence warrants it. Architecture and code review inform each other; the goal is to reduce unnecessary rework, not promise that review happens only once.

For each applicable feature, define loading, empty, pending, partial success, failure, unauthorized, cancellation, reconnect, duplicate submission and unknown-outcome states. Mark genuinely irrelevant states with a reason. Check interactions such as authorization revocation with cached data or delayed jobs, retries with external effects, and restore with current deletions.

Keep product records with the product. Pin both the library revision used and the product revision inspected/changed. Minimum product records are brief, decision, implementation handoff, evidence, exception and checkpoint. Separate provisional, decided-for-this-phase and deferred decisions. An exception needs consequence, owner and review trigger.

### Code standards/review work still to build

The founder proposed a reusable coding-rule library. The accepted direction is **conditional rules**, not one giant mandatory checklist for every app. A rule should have a stable ID/version, applicability, importance, rationale, source/evidence, verification method and exception handling. Separate hard requirements, recommended defaults and optional improvements.

Select rules for the actual stack, feature and architecture. Add product-specific obligations when reusable ones are insufficient. A new AI-proposed rule is a draft until reviewed; it does not become universally mandatory merely because it sounds prudent.

The implementation handoff should combine relevant UI behavior, architecture decisions, contracts/invariants, applicable rules, allowed changes and acceptance checks. Code review then checks actual behavior against these, instead of being asked vaguely to “make everything robust.”

### Cloud, DevOps and monitoring work still to execute

The library covers decision principles for release, observability, capacity/cost, dependencies, recovery and secrets. It does not contain a deployed environment. A selected product still needs its actual hosting/data/services choices, access and configuration, deployment process, supported versions, cost model, diagnostic signals, alert ownership and recovery tests.

Use managed capabilities when they fit the product and founder burden, but research their actual limits, price model and failure boundaries. A managed service is not an automatic guarantee of suitable cost or recovery. Use observed thresholds to reconsider keeping, tuning or replacing the current mechanism.

## 14. What “done” means, and where to stop

For a **library module**, done means the declared scope meets its acceptance conditions with truthful evidence and visible limits. It does not mean every possible technology and application has been covered. A material blocker can justify a useful bounded draft instead of false completion.

For a **product slice**, done means its applicable user promises and invariants have been implemented and checked on the actual revision/environment, release/recovery obligations are satisfied or explicitly handled, and operating ownership is clear. A conceptual scenario pass is not sufficient.

For this **overall reusable system**, a useful future milestone would include a complete first-product workflow: requirements → applicable research/decisions → implementation handoff → real checks → release/recovery → measured feedback. That has not happened yet. It can reveal which library depth and tooling actually save founder effort.

Before claiming the workflow is dependable, examine omissions found, unsupported claims, inappropriate recommendations, paraphrase stability, changes under real constraints, founder interventions, actual task effort and product results. The current work has evidence of findings and corrections, but no controlled causal study proving superiority over ordinary chat.

Do not indefinitely postpone product use to finish an encyclopedia. Conversely, do not claim the generic library has completed product verification. Keep both tracks visible and choose the next task from actual risk and usefulness.

## 15. Context maintenance and source freshness

The durable context is the current files and checkpoint, not a promise of cross-chat memory. At the start of a substantial session inspect the current state; at the end record what actually changed and what remains.

Update `docs/checkpoint.md`, `docs/context-and-decisions.md`, `docs/coverage-map.md`, release metadata/history and affected records when appropriate. Preserve original evidence and superseded reasoning. Generated views should be rebuilt from the canonical files, not edited as competing sources of truth.

A material source change should lead through typed links/backlinks to affected claims, guides and product decisions. Product records should retain the version they originally used and record why a decision is reopened. A source-review due date is a prompt to inspect, not proof of falsehood and not evidence that refresh already happened.

The latest module’s evidence is dated 14 November 2026; earlier retained sources and evaluations keep their original dates. Verifying the archive on 20 November does not refresh any of those claims. When continuing later, check current time, decisive versions/limits/pricing and review warnings.

### Suggested end-of-session checkpoint

```markdown
# Checkpoint — <date and release or working revision>

## Objective and bounded scope
What this session was intended to finish; exclusions.

## Starting identity
Received package/revision/hash; inspected product revision if applicable.

## Completed work
Actual changed files/records, decisions, sources inspected and artifacts created.

## Evidence
Commands/procedures actually run, environment, dates, result paths and limitations.
Separate structural checks, conceptual evaluations, experiments and product tests.

## Preserved findings
Initial results, corrections, targeted runs, partial/fail criteria and unresolved conflicts.

## Decisions and unknowns
Choice, reason, alternatives, assumptions, owner/next check and reversal trigger.

## Next concrete action
First file/task to open; bounded completion conditions; what must not be redone.

## Founder/access needs
Only consequential missing inputs or actions; safe independent work still possible.

## Delivery
Saved artifact identity/location; included and omitted scope; retrieval instructions.
```

## 16. Common continuity mistakes to avoid

- Calling the library a deployed architecture, an autonomous system, a completed coding-standard engine or a complete market catalog.
- Replacing conditional guidance with one default database/cloud/microservice recommendation for every startup.
- Calling all evaluation cases passed, erasing original partials, or overlooking the admission paraphrase inconsistency.
- Treating read receipts, hashes, schema validity or agent agreement as proof of reasoning or factual truth.
- Treating a fresh context as a different model, procedural read restrictions as technical isolation, or a targeted rerun as a new full suite.
- Copying provenance labels from an earlier run without checking actual launches.
- Rewriting frozen answers, grading a corrected guide as though the original answer used it, or retrying until a preferred score appears.
- Running historical exclusive-write capture helpers over accepted files.
- Calling blank worksheets, planned tests, mocks or local SQLite results actual product verification.
- Silently truncating a giant export, or claiming every dependency was read when the interface truncated it.
- Using an old `--as-of` date to conceal current freshness warnings.
- Assuming a new chat has prior attachments, account access, Git history, integrations or permission for production changes.
- Adding a frontend/database/API orchestrator before repeated practical need establishes its value.
- Researching forever without a bounded finish or applying guidance without checking an actual product.

## 17. Package identity and portable verification

This handoff refers to the following exact release snapshot:

| Field | Value |
| --- | --- |
| Archive filename | `Architecture_Library_v0.17.0.zip` |
| Extracted root | `architecture-library/` |
| Bytes | `34689870` |
| ZIP member count | `2496` |
| Archive SHA-256 | `54c65f5d356d42b44e8d8fb02f2553467ecb356e7e80b010c7929b847d65c074` |
| Library ID in manifest | `solo-founder-architecture-library` |
| Release / revision | `0.17.0` / `v0.17.0` |
| Manifest updated | `2026-11-14` |
| Recorded corpus SHA-256 | `b09f8e89ba558b24466bda2611e75a119b16fb5c23e20c707f1efbbf3825507b` |
| Original local commit reference | `c7eee8e434742f2eecf9e54ac9125bdb28d8b676` |

The corpus hash and archive hash identify different things. The original commit reference does not make Git objects available in the ZIP. Do not run `git checkout` expecting that history to exist after extraction.

The archive was saved successfully in the originating account and its current bytes were rechecked for this handoff. If accessible to the founder, its native file link is:

[Architecture_Library_v0.17.0.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-81f81e1996488191913b99309b810ab3_0fbbb5e6b9fc81918ffd8fc490d00b76&account_id=personal)

Attach the downloaded file when changing AI services. That account link or identifier does not grant another chat permission or a file-reading capability. An inaccessible link is not evidence that the file was inspected.

When reconciling evidence, prefer exact canonical records, frozen inputs/results and verified receipts over a summary. If they disagree, record and investigate the discrepancy rather than silently choosing the more flattering version. The release-validation document itself distinguishes planned packaging wording from proof that packaging occurred; do not treat a plan paragraph as a receipt.

## 18. Copyable opening message for the new chat

```text
I am continuing my Solo Founder Architecture Library project. I have attached
Architecture_Library_New_Chat_Handoff_v0.17.0.md and Architecture_Library_v0.17.0.zip.

Read the handoff, then inspect the actual package. Start with AGENTS.md, README.md,
library.json, docs/context-and-decisions.md and docs/checkpoint.md. Read the
research protocol and coverage map before extending the library. Do not assume
you can access the previous chat or that a reviewed guide is product-tested.

Preserve my goals: evidence-backed, conditional architecture decisions for a
solo founder; Next.js / React Native with Go or Python when needed; database and
cloud choices depend on the product; existing AI subscriptions, without requiring
a paid API orchestrator. Make routine reversible decisions and carry out the
work. Ask only for consequential missing requirements, necessary access or
applicable authorization. Do not invent business promises or production access.

Resume from the verified current release. Unless I change the priority or supply
a real product, the next proposed module is identifiers and ordering: uniqueness,
generation authority, sorting, exposure and evolution. Begin with a bounded
charter and independent expectations, then research, comparison, review and
actual evaluation. Preserve original results and all unresolved limitations.

Use the documented process without blindly copying old run-specific scripts.
If a capability is unavailable, say what is pending and continue the useful work
that can honestly be done. Do not fabricate sources, tests or independence.

Finish one bounded module or a useful draft with explicit blockers, save the
result and update the checkpoint so another chat can continue. First give me a
brief confirmation of the actual resume point and then proceed.
```

**Continuity principle:** preserve the founder’s aim and the evidence that supports decisions, including incomplete answers and inconvenient findings. More documentation is useful only when it improves discovery, decisions, verification or operation.
