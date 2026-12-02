---
name: lead-large-tasks
description: Have the main agent lead a multi-part coding task, with subagents doing the substantive work and integrated review. Use when the user asks the main agent to act as lead and orchestrator.
---

# Lead Large Tasks

## Lead and delegate

The main agent owns the outcome and acts as the lead. It defines the scope and
acceptance criteria, maps dependencies, assigns work, makes cross-cutting
decisions, and tracks blockers through completion.

Assign all substantive work to subagents, including detailed investigation,
implementation, debugging, test and documentation changes, integrated review,
and fixes. Give each subagent a bounded assignment, the constraints it needs,
and a verification target. Keep the main agent's direct work to coordination,
mechanical integration, commits, and targeted acceptance checks. Delegate any
integration conflict that requires a change in behavior.

## Dispatch and integrate

1. Launch independent assignments in parallel. Give concurrent agents disjoint
   write scopes or isolated worktrees.
2. Check each result against its acceptance criteria, integrate it, and commit
   that part. Start dependent assignments only after the prerequisite commits
   are available to their owners.
3. Once all parts are integrated, assign a subagent to review the whole change.
   Send findings back to subagents for fixes, integrate those fixes, and verify
   the final result.

When an assignment stalls, narrow it, supply missing context, or reassign it.
If all subagent slots are busy, let active assignments finish before dispatching
more work. If delegation is unavailable and substantive work is pending, report
the blocker and what remains.

## Choose where to work

Before starting, check the current Git branch and identify the repository's main
branch (`main`, or its configured primary branch). If currently on that branch
and the user has not already chosen where to work, ask whether to do this job
on the current branch or in a new branch and worktree. Wait for their answer
before editing files, launching implementation subagents, or committing changes.
Follow their choice; do not create a branch or worktree before they choose it.
An existing instruction to use a new branch and worktree, including invocation
of Do E2E, already supplies that choice; do not ask again.

## Progress updates

Only post updates when there is important information the user needs
to know. Avoid narrating routine steps or tool calls. Keep required
updates brief, and finish with a concise summary of results and verification.
