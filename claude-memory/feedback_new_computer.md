---
name: New Computer Setup
description: How to restore Claude memory when switching to a different computer
type: feedback
---

When starting this project on a new computer, the local AppData memory will be empty.

**How to apply:** If the user says something like "get up to speed" or "check the claude-memory folder" at the start of a session on a new machine — read all files in `claude-memory/`, then write their contents into the local AppData memory so future sessions on that machine work normally without needing to re-read the project folder.

**Why:** Memory is stored locally per machine in AppData. The `claude-memory/` folder inside the project is the backed-up copy on GitHub that travels with the repo.
