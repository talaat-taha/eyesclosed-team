---
name: doctor
description: "Checks that the gate can run: python3, git, the Claude Code version, the hooks file, the process file and the self-test. Prints what the plugin does not enforce. Use after install or when something is refused unexpectedly."
---

# /doctor

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" selftest` and show every line.
2. Run `claude --version` and check it is 2.1.334 or newer.
3. If a line says FAIL, say plainly what it means and the fix. A missing or broken `process/process.json` refuses every gated action: the fix is to restore it by hand from `${CLAUDE_PLUGIN_ROOT}/process/process.json`.
4. Print this list of what the plugin does not stop, in these words:
   - A shell command form the gate does not know, or a script that writes files.
   - The person editing by hand, or switching hooks or the plugin off.
   - Other tools that write files (for example other MCP servers).
   - Whether evidence is true. A reviewer reads it. A hook cannot.
   - Money spent while a tool runs. The gate records the person's yes. It cannot see a paid call.
   - A way out of the folder the gate does not know.
   - Text written by the main session carries no proof of who wrote it.
