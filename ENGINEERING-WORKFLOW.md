# Windows-native Codex engineering workflow

Work in the Codex interface on Windows. Use it for planning, code edits, shell commands, tests, and review. Use the existing Codex account within its included availability. If a workflow needs a paid API, a subscription upgrade, or purchased credits, stop that workflow and report the blocker. Keep Firstmate installed and inactive.

## Default development loop

1. Open the target repository in Codex. State the goal, acceptance criteria, and files or behavior outside scope. Ask Codex to read the repo instructions and check `git status` before editing.
2. Ask Codex to implement a small, testable change. Validate it with the repository’s existing linters, tests, and build commands. Keep the change local.
3. Ask Codex to review the diff against the acceptance criteria and summarize the evidence, untested behavior, and remaining decisions.
4. Approve any commit, push, pull request, or merge explicitly for the named repository and branch. Keep repository hooks and publishing gates opt-in.

A reusable prompt for step 1 follows.

> Read the repository instructions and inspect the current Git status. Propose the smallest change that meets these acceptance criteria. After implementation, run the existing checks, review the diff, and report results and gaps. Stop before any commit, push, pull request, or merge.

## Use a skill when it helps

In a Codex prompt, type the dollar-prefixed skill name or choose it from the skill picker. Run the Backpass commands through Codex’s shell tool.

| Tool | When to use it | How to invoke it |
| --- | --- | --- |
| Kun | Sanity-check an architecture decision, debug a difficult issue, or get a second perspective on a tradeoff. | `$kun Evaluate this design against these constraints and recommend the smallest workable option.` Kun refreshes its local cache from public sources. Ask for advice in chat before requesting edits. |
| Vision | Turn a repository’s real history into contribution criteria or stress-test an existing vision. | `$vision Review this repository’s history and draft or refine its vision.` Use the local review board inside the Codex in-app browser when available. Approve the draft before writing it. When the in-app board is unavailable, ask Codex in chat for a regular vision draft and review. |
| No Mistakes | Run an explicitly approved delivery gate when the repository and branch warrant it. | Begin with `$no-mistakes Inspect readiness for <repo>/<branch> without starting the gate.` Use native Codex diff review and local tests for routine work. Before enrollment or execution, explicitly approve the Git actions the pipeline may take. It can create commits, push, and open a pull request. Keep the daemon stopped and repositories unenrolled until the gate is needed. |
| Backpass | Review recurring friction in a project after it has enough relevant Codex sessions. | Ask Codex to run `backpass scan --strict --host none` and show which sessions would be considered. When you approve analyzing that history, run `backpass --strict --host none` with the existing Codex-only configuration. Review the proposed edits in Codex, then use `backpass apply --no-ui` for the edits you approve. Start with project scope. |
| Stow | Save a specific decision, convention, or handoff worth retaining across sessions. | `$stow Save these project decisions using the repo’s existing notes convention.` Review the local changes in Codex. |

Backpass sends distilled session material to the authenticated Codex harness for model analysis. If it asks for a paid API or a second account, stop after the local scan.

Firstmate remains idle. Revisit it only when a real project needs multiple independently supervised coding lanes and the native Windows crew workflow can pass a live reliability test. Day-to-day development can start in Codex with the loop above when the project is authorized.
