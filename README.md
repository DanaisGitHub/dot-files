# Dotfiles

Portable configuration for the development environment.

## Tracked configuration

- `nvim/`: Neovim configuration and plugin lockfile.
- `tmux/tmux.conf`: tmux settings. Plugins themselves are intentionally not tracked.
- `shell/`: Bash startup files.
- `ghostty/config`: local desktop terminal configuration.
- `opencode/`: global OpenCode configuration, commands, skills, local plugins, and Node dependency manifest.
- [`hermes/`](hermes/README.md): optional rootless Docker gateway, owner-only Telegram assistants, shared MCP sign-in, and OpenCode planning and phone access.

Downloaded plugins, caches, language servers, SSH keys, tokens, and other machine-specific state are deliberately excluded. Neovim bootstraps `lazy.nvim` and restores plugins from `lazy-lock.json` when it starts. Install tmux plugins with TPM after installing the configuration.

## OpenCode

OpenCode V2 installation, authentication and rollback are documented in
[OPENCODE-V2.md](OPENCODE-V2.md).

The installer links `~/.config/opencode` to the checkout's `opencode/`
directory. The examples for a new clone use `~/.dot-files`; the live
development VPS links to `~/.dotfiles/opencode`.

- Skills: `~/.config/opencode/skills/<name>/SKILL.md`
- Commands: `~/.config/opencode/command/<name>.md`
- Local plugins: `~/.config/opencode/plugins/<name>.ts`

`package.json` and `package-lock.json` are tracked so local TypeScript plugins can import `@opencode-ai/plugin`. `node_modules`, OAuth credentials, and other runtime state are not tracked. After cloning on a new machine, run `npm ci` in `~/.dot-files/opencode` if local plugins need those dependencies.

### Optional desktop MCP servers

Playwright, Chrome DevTools and Pencil are machine-local. A headless installation
can skip them. On a Linux desktop with **Google Chrome stable** installed and
**Node 22.12+ (22.x) or Node 24+** on OpenCode's `PATH`, run from the checkout:

```bash
tools="$HOME/.local/share/opencode/browser-tools"
mkdir -p "$tools"
npm install --prefix "$tools" --save-exact @playwright/mcp@0.0.83 chrome-devtools-mcp@1.11.0
cp -n opencode/desktop-mcp.example.jsonc ~/.config/opencode/opencode.jsonc
```

OpenCode loads the local `opencode.jsonc` alongside the shared `opencode.json`.
If the local file already exists, merge the desired `mcp.servers` entries from
the example into it. If your browsers already use custom config files, keep
their existing `--config` arguments there to retain profiles and launch options.
Run `opencode reload`, then check the connections with `opencode mcp list`.

Pencil is disabled in the example. To enable it, set its command to the MCP
executable in a **permanently installed or extracted** Pencil distribution (or
link that executable to `~/.local/bin/pencil-mcp`), then set `disabled` to `false`
in the local copy. An AppImage's temporary `/tmp/.mount_*` directory disappears
when the app exits.

## Install locally

The installer creates symlinks from the home directory to this repository. On the first local run, `--adopt` moves existing files to a timestamped directory under `~/.dotfiles-backup` before linking this repository.

```bash
cd ~/.dot-files
bash install.sh --adopt --desktop
```

Use `--desktop` only on a machine that runs Ghostty. For a fresh headless
Fedora installation, see [Native setup](VPS-SETUP.md#native-setup). To link
only the dotfiles, omit `--desktop`:

```bash
cd ~/.dot-files
bash install.sh
```

After tmux starts, install its plugins with `prefix` then `I` (capital i).
If OpenCode hasn't picked up a configuration change through the symlink,
run `opencode reload`.

## Neovim and OpenCode V2

The pinned setup requires Neovim 0.12+ and tree-sitter-cli 0.26.1+.
CodeCompanion provides editor chat through `opencode acp`, using OpenCode's
existing authentication. Its release is pinned in the plugin specification and
`nvim/lazy-lock.json`.

- **Space a c** or **Ctrl+a** in Normal mode: toggle the existing chat.
- Select code, then **Space a s** or **Ctrl+a**: add just that selection to chat.
- **Space a n**: start a new chat.
- **Ctrl+x**: open the editor action palette.
- **Ctrl+.**: toggle the separate OpenCode terminal.

In chat, type your request, press `Esc`, then `Enter` to send it. Use
`#{buffer}`, `#{diagnostics}`, or `#{diff}` to attach context, `ga` to change
adapter/model, and `/resume` to select an existing ACP session. Open the editor
from the intended project directory so the agent receives the correct workspace.

The default editor model is `openai/gpt-6-astra`. Set `OPENCODE_NVIM_MODEL` to an
available `provider/model` before starting Neovim to override it per machine.
For example, choose a model from `opencode models` on the work laptop. Editor
chat and the terminal have separate conversations by default. The generic
CodeCompanion inline/HTTP actions require their own HTTP adapter; this setup
configures OpenCode-backed **chat**.

See [Neovim shortcuts](nvim/nvim-cheatsheet.md) and
[tmux shortcuts](tmux/tmux-cheatsheet.md). For learning the existing tools,
practical workflows and deferred setup recommendations, see
[Neovim, OpenCode and tmux learning priorities](NVIM-WORKFLOW-LEARNING.md).
Historical workflow research is in
[AI-WORKFLOW-REVIEW.md](AI-WORKFLOW-REVIEW.md).
See [suggested dotfile improvements](IMPROVEMENTS.md) for follow-up work.

## Go debugging in Neovim

`gopls` explains code as you edit it. The debugger shows what happens when
you run it. Opening a Go file loads the debugging plugins.

| Tool | Purpose |
| --- | --- |
| Delve (`dlv`) | Runs the Go program or test, stops at breakpoints and reads variables, goroutines and stack frames. |
| `nvim-dap` | Connects Neovim to Delve using the Debug Adapter Protocol. Controls breakpoints, stepping and execution. |
| `nvim-dap-go` | Starts Delve locally, provides Go launch options and finds the test under the cursor. |
| `nvim-dap-ui` | Displays variables, watches, breakpoints, call stacks and the debugger console. |
| `nvim-nio` | Runs asynchronous tasks for the debugger UI. |
| Tree-sitter Go parser | Identifies Go tests and subtests for `nvim-dap-go`. |
| Mason | Installs `delve` and adds `dlv` to Neovim's `PATH`. |

`setup-native.sh` installs Delve through Mason unless `dlv` is already
available. For a symlink-only install, put Go on your `PATH`, restart Neovim
and run `:MasonInstall delve` if `:echo exepath('dlv')` is empty.
The plugin versions are pinned in `nvim/lazy-lock.json`.

Start with [breakpoints, Go tests and stack traces](nvim/nvim-cheatsheet.md#go-debugging).

## Development VPS

The [VPS setup guide](VPS-SETUP.md) records the Fedora Cloud host,
capacity checks, and the active dotfile links. From the laptop, connect and
start or reattach to the main tmux session:

```bash
ssh -t myvps-dev 'tmux new-session -A -s main'
```

The VPS workflow is native rather than container-based:

```text
Ghostty -> SSH -> tmux -> Neovim/OpenCode
```

The root-level `Containerfile` and `compose.yaml` are optional for native
development. The separate [Hermes setup](hermes/README.md) uses rootless Docker.

## Put it on GitHub

Review the existing files before committing and pushing changes:

```bash
cd ~/.dot-files
git status
git add <reviewed-files>
git commit -m "Describe the changes"
git push
```

Do not add SSH keys, API tokens, password-store data, shell history, or private `.local` overrides to this repository.
