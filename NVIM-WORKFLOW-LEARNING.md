# Neovim, OpenCode and tmux: learning priorities

Review date: 2026-09-17.

## The actual problem

Danai is a mid-level developer who understands code, knows some basic Vim
motions, and uses coding agents extensively through OpenCode and tmux.
The main difficulty is **not knowing how to use Neovim and its existing tools**.
It is not a shortage of plugins.

The goal is to become comfortable navigating, editing, reviewing and verifying
real code with the current setup. More tools only help when they solve an
identified problem in that workflow.

When helping with this setup:

- Assume programming competence, but explain Neovim-specific concepts.
- Teach one concrete workflow at a time using the actual configured bindings.
- State the starting mode, exact keys, expected result and how to exit.
- Distinguish built-in features, installed plugins and proposed additions.
- Explain why an action is useful, rather than listing shortcuts without context.
- Prefer using existing tools before recommending replacements or more plugins.
- Treat the recommendations below as a backlog, not an installation request.

## What is already available

| Tool | What it does | Learning target |
| --- | --- | --- |
| Telescope | Searches for files and other editor information | Find a file and search project text |
| Harpoon 2 | Keeps a short list of frequently used files | Switch between implementation, tests and related code |
| Language servers | Definitions, references, rename, diagnostics and completion | Navigate and understand unfamiliar code |
| [Go debugger](README.md#go-debugging-in-neovim) | Delve, nvim-dap, nvim-dap-go and nvim-dap-ui | [Pause a test, inspect variables and follow the call stack](nvim/nvim-cheatsheet.md#go-debugging) |
| Treesitter | Structural highlighting and folding | Read code and collapse irrelevant sections |
| Conform | Formats code | Understand formatting on save and manual formatting |
| Fugitive | Git operations inside Neovim | Inspect the working tree and review diffs |
| Gitsigns | Changed-line signs and single-hunk preview, staging and reset | Accept or discard one hunk of an agent's edit |
| Diffview | All changed files side by side in one tab | Review a whole change before committing |
| Undotree | Displays branching undo history | Recover an earlier edit without guessing |
| CodeCompanion | Editor chat configured for OpenCode over ACP | Ask about selected code; distinguish editor chat from terminal sessions |
| tmux | Persistent terminal sessions, windows and panes | Move between editor, agent and tests |
| OpenCode | Delegates coding and investigation tasks | Scope work, inspect results and verify behavior |

References: [Neovim cheat sheet](nvim/nvim-cheatsheet.md),
[tmux cheat sheet](tmux/tmux-cheatsheet.md),
[editor chat configuration](README.md#neovim-and-opencode-v2).
Bindings below describe the review-date configuration; check those files after
future configuration changes.

## Learn these workflows first

### 1. Open, edit, save and return

From the project directory, run `nvim`.

- In Normal mode, press `Space`, `p`, `f` to open Telescope's file picker.
- Type part of a filename, use `Ctrl+n` / `Ctrl+p` to select, then `Enter` to open.
- Press `i` to enter Insert mode and type. Press `Esc` to return to Normal mode.
- Type `:w` and press `Enter` to save. Use `u` to undo and `Ctrl+r` to redo.
- Type `:q` and press `Enter` to close the window; unsaved changes prevent quitting.
- In a Telescope picker, `Esc` leaves Insert mode; `q` in Normal mode closes it.

Understand the distinction between a **buffer** (an open file in memory), a
**window** (a view of a buffer), and a **tmux pane** (a separate terminal).

### 2. Follow code without losing your place

With a language server attached, in Normal mode:

- `gd`: jump to a definition.
- `Ctrl+o`: return to an earlier cursor location in the jump list.
- `K`: show documentation for the symbol under the cursor.
- `Space v r r`: request references to the symbol.
- `Space v r n`: rename the symbol through the language server.
- `]d` / `[d`: next / previous diagnostic.
- `Space v d`: show the diagnostic under the cursor.

If a command opens another window, `Ctrl+w w` cycles editor windows. Use `:q`
to close a help or results window. For hover documentation, `Esc` dismisses the
popup when applicable. These are editor operations, not tmux pane switches.

### 3. Keep a small working set

In Normal mode:

- `Space a`: add the current file to Harpoon.
- `Ctrl+e`: open the Harpoon list; select an entry and press `Enter`.
- Current direct file shortcuts: `Ctrl+h`, `Ctrl+t`, `Ctrl+n`, `Ctrl+s`.

Start with the implementation file and its test file. Learn the benefit of
stable file bookmarks before changing their bindings. Harpoon's current
Control-key mappings overlap with other useful editor/terminal conventions.

### 4. Review an agent's changes

1. Give OpenCode a scoped task and the expected behavior.
2. Return to Neovim. Externally changed files reload when Neovim regains focus
   or you switch buffers; `:checktime` forces a check.
   Neovim protects locally modified buffers from silent replacement.
3. Press `Space gd` to review every changed file in Diffview (`Space gq`
   closes it), or use `:Git` to open Fugitive status. On a changed file, `=`
   toggles its inline diff. Use `:q` to close the status window.
4. Open changed code, follow definitions and inspect associated tests. In a
   changed file, `]h` and `[h` jump between hunks and `Space hp` previews one.
5. Run the project's documented verification commands in a tmux pane.
6. Ask a focused question about any implementation or domain detail you do not
   understand. Agent output is useful material to read and investigate.

For repositories with an outer Git wrapper and an inner SVN working copy,
Fugitive shows Git's view; official SVN changes still need SVN tooling.

### 5. Move between editor, agent and tests

The current tmux prefix is `Ctrl+b`. Release it before pressing the next key.

- Prefix, `|`: split side by side in the current directory.
- Prefix, `-`: split above/below in the current directory.
- Prefix, `h` / `j` / `k` / `l`: select a pane.
- Prefix, `z`: zoom the current pane; repeat to restore the layout.
- Prefix, `d`: detach while leaving the tmux session running.
- From the shell, `tmux attach` reconnects to an existing session.

A useful layout has Neovim, OpenCode and tests/logs readily available. Learn
that loop before introducing multiple concurrent agents or complex layouts.

## Comparison with TJ DeVries and ThePrimeagen

This compares their public configurations and Kickstart as inspected on the
review date. Published dotfiles are not proof of their exact live environments.
Kickstart is a separate starter configuration, not TJ's complete personal setup.

- **Prime overlap:** Telescope, Harpoon, language servers, Treesitter, Conform,
  Fugitive and Undotree already cover much of the same core functionality.
  His published configuration also includes debugging and test integrations.
- **TJ overlap and useful differences:** his configuration includes Harpoon,
  Telescope, Oil, Mini text objects/surround and quickfix helpers. His Harpoon
  `Space 1` through `Space 5` bindings are an approachable alternative.
- **Kickstart ideas:** shortcut discovery with Which-key, changed-line review
  with Gitsigns, Mini editing helpers and a small status line.
- **Prime's tmux idea worth borrowing:** a fuzzy project/session picker that
  opens or switches to a project's persistent terminal workspace.

The useful lesson is fast, familiar workflows. Copying every plugin or shortcut
does not create that familiarity.

## Deferred improvements

### Neovim

| Candidate | When it is useful |
| --- | --- |
| Which-key plus mapping descriptions | Forgetting available shortcuts; the most directly relevant learning aid |
| Persistent undo | Wanting undo history to survive editor restarts; `undofile` was off at review time |
| More Telescope mappings | Ready to use live grep, buffers, recent files, symbols and diagnostics |
| Mini surround and Mini AI | Comfortable with basic operators and ready for richer text objects; Mini AI is not an AI agent |
| Oil | Finding directory browsing and file moves cumbersome with netrw |
| Mini statusline | Needing clearer mode, file and diagnostic information |
| A Fugitive diff shortcut | Regularly reviewing changes; use the installed tool first |
| Neotest with a Go adapter | Repeatedly wanting focused tests inside the editor instead of a terminal |

Discoverable mappings deserve attention before another AI integration. Any
unified tmux/Neovim navigation bindings must account for the existing Harpoon
shortcuts.

### OpenCode

- A real `/review-changes` command for concrete regressions and missing checks.
- A project-specific `/verify` command using the actual working directory and
  verification commands.
- An `/explain-change` command covering control flow, trade-offs and relevant
  business context.
- Familiarity with built-in `/diff`: working-tree scope for current edits,
  branch scope for a complete feature.
- Attention notifications, verified through the actual SSH/terminal setup.
- Worktree-aware sessions when independent simultaneous tasks become useful.

V2 terminal preferences belong in `~/.config/opencode/cli.json`. New global
commands belong in `~/.config/opencode/commands/`; the legacy singular
`command/` directory remains supported.

Review-date findings: `/worktree` references a tool unavailable in the inspected
session and unsupported by the empty global plugin directory.
`/plannotator-review` only asks the agent to acknowledge that a UI is opening;
the command alone does not launch that UI. Repair and verify these before
treating them as available workflows.

### tmux

- A fuzzy project/session picker using the already installed `fzf`.
- Properly installed Resurrect and Continuum for session layout restoration.
  They do not preserve arbitrary running processes or live agent execution.
- An SSH-compatible clipboard path, commonly OSC 52, tested end to end.
- Focus events and correct terminal/true-colour reporting.
- Optional `vim-tmux-navigator` after resolving shortcut conflicts.

Review-date findings on this host:

- Eight plugins were declared, but only TPM was installed in the plugin directory.
- Continuum's required Resurrect dependency was missing from the configuration.
- Copy mode invoked `wl-copy`, but this shell had no `WAYLAND_DISPLAY`.
- Neovim health checks reported disabled tmux focus events and inconsistent
  terminal reporting.

These observations are machine-specific snapshots, not claims about every
machine using these dotfiles. CPU/network status meters are lower priority
than dependable copying, navigation and restoration.

## Sources

- [TJ's public Neovim configuration](https://github.com/tjdevries/config.nvim)
- [Kickstart](https://github.com/nvim-lua/kickstart.nvim)
- [Prime's public Neovim configuration](https://github.com/ThePrimeagen/init.lua)
- [Prime's tmux configuration](https://github.com/ThePrimeagen/.dotfiles/blob/master/tmux/.tmux.conf)
- [OpenCode V2 CLI settings](https://opencode.ai/v2/docs/cli/config)
- [OpenCode V2 commands](https://opencode.ai/v2/docs/commands)
- [Continuum dependencies and restoration](https://github.com/tmux-plugins/tmux-continuum)

Related historical research: [AI workflow review](AI-WORKFLOW-REVIEW.md).
