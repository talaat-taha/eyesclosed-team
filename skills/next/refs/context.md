# Context

Context is a budget. Each role loads only what its brief names.

| Role | Loads |
|---|---|
| Any owner | its brief, its step guide, the files the brief lists |
| Reviewer | its brief, the output file and files it names, the exit list, and what the reviewer table in `templates/brief.md` lists for the step (the standard, the spec, the preview and so on); nothing from the owner's argument |
| Orchestrator | `ideas/<id>/status.md`, `idea.md`, the latest handoffs |

What survives a clear or a compaction is files: the idea folder, the handoffs, the decisions in `docs/decisions/`, `ideas/index.md` and `learn.md`. The session-start hook prints the status again. Anything said only in the conversation does not count.
