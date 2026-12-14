# Working on DRIFT

Use the Windows-native Codex interface and PowerShell in `W:\DRIFT`. Read [PROJECT_BRIEF.md](PROJECT_BRIEF.md), [ENGINEERING-WORKFLOW.md](ENGINEERING-WORKFLOW.md), and [DECISIONS.md](docs/DECISIONS.md) for the original context, operating workflow, and subsequent decisions. The brief remains the original handoff. The decision log records approved changes and clarifications. Surface genuine conflicts before proceeding.

## Current authorization

The developer accepted revised Section 3. D22 authorizes the lifecycle part of Section 5 and minor dashboard corrections. Finish this slice and stop for review. The public CLI and loopback application serve evidence and bounded G3 answers. BM25 remains the default, dense and hybrid use the existing local BGE, and R1 stays offline and public-only. Generation research is closed for this release. Local and hosted LLM inference and serving stay disabled. Preserve the 990-passage corpus, model artifacts, prior receipts and the 41-attempt hosted ledger. Held-out evaluation, further retrieval or model work, CI and Git publishing require separate approval. Unreviewed labels and semantic grades remain provisional. Firstmate stays inactive. Use `$kun` for consequential technical critiques. Defer `$vision` history analysis until meaningful repository history exists. No Mistakes stays unenrolled and its daemon stays stopped. Backpass analysis requires explicit approval and project-scoped Codex history.

## Development rules once authorized

- Check `git status --short --branch` and preserve existing changes. Use one slice from the [implementation plan](docs/IMPLEMENTATION_PLAN.md) at a time. Git commits, pushes, PRs, merges, and publishing or hook enrollment require explicit approval for the named repository and branch.
- Use existing tools and project-local dependencies where approved. External API spending is ₹0. Paid APIs, purchased credits, WSL2, required virtualization, additional global tooling, and Codex as a DRIFT inference backend are outside scope.
- Keep release resolution, access, and evidence eligibility in deterministic code. Treat documents and model output as untrusted data. Never execute retrieved or generated code, or expose restricted data through debug paths.
- Preserve source pins, fixtures, and test oracles. The implementation cannot silently rewrite human labels, tune against the held-out set, or replace a missing runtime with a paid service.
- Run the documented validation for the slice, review the diff, and report actual results, including gaps and failures. Record changes to architecture or acceptance criteria in the decision log.
