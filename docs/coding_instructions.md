# Coding Instructions
The project uses a compact programming style while preserving readability.

## Rules
- Keep code as compact as reasonably possible.
- Do not add unnecessary blank lines; use at most one blank line, and only when separation is useful.
- Keep simple definitions on one line when they remain readable, for example: `def add(a, b): return a + b`.
- Avoid starting a new line after `:` unless the body needs several statements or the line would become too long.
- Prefer concise, readable expressions over artificially expanded code.
- When modifying project code, provide every complete file that must be changed, not isolated snippets.
- For json, try to inline when you can, example a list of states is a succession of lines like this "surprised":  {"type": "flash", "color":  [255, 255, 255 ],  "period":  0.22, "brightness":  1.0}.

## Patch delivery workflow (Windows / PowerShell)
- Deliver ONE ZIP file only, named `spyturtle_<topic>_patch.zip`, containing `apply_patch.ps1`.
- User downloads the ZIP into `$HOME\Downloads`; do not require moving it or downloading a separate script.
- User opens PowerShell in the local `spy_turtle` repository and pastes at most four or five lines:
  ```powershell
  $zip = "$HOME\Downloads\spyturtle_<topic>_patch.zip"
  $dest = "$HOME\Downloads\spyturtle_<topic>_patch"
  Expand-Archive -Path $zip -DestinationPath $dest -Force
  & "$dest\apply_patch.ps1" -Repo (Get-Location).Path
  ```
- Script uses `-Repo`, checks expected source, makes backups, installs files, and verifies changes.
- Keep this workflow for all future Spy Turtle patches.
