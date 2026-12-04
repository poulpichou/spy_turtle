# ChatGPT interaction conventions — Spy Turtle

## Delivery and installation
- The user does **not** manually move, edit, or merge project source files.
- Deliver code changes as a downloadable ZIP containing a self-contained patch directory and an `apply_patch.ps1` script.
- The patch script must accept `-Repo` (absolute path to the repository), perform all file edits itself, and fail clearly if expected code differs. Prefer idempotent patches.
- Always include one ready-to-copy **PowerShell block** that downloads nothing implicitly, expands the ZIP from `$HOME\Downloads`, invokes the patch script with `-Repo (Get-Location).Path`, then runs explicit `git add`, `git commit`, and `git push` commands.
- Use stable ZIP and directory names; ensure the commands match the ZIP structure exactly.
- Keep installation instructions concise; never ask the user to open, copy, or modify source files by hand.
- On the Raspberry Pi, give a separate short `git pull` / restart / test command block when appropriate.

## Code and review
- Keep Python and Markdown compact, without unnecessary blank lines; use one-line expressions where readable.
- Prefer complete files or automated patches over partial code snippets.
- Preserve existing features and distinguish tested behavior from assumptions.
- Add focused diagnostics and include copy-paste commands for verification.
- When a change affects conversation or audio, measure capture/VAD, STT, LLM, TTS preparation and playback separately.

## Persistent instruction
- Read `doc/interaction_chatgpt.md` before preparing any further Spy Turtle code delivery. Update it when the user changes the collaboration workflow.
