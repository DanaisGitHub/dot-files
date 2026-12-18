# Contabo VPS Development Environment

## Host specifications

Verified on the development VPS on 2026-12-12.

| Resource | Configuration |
| --- | --- |
| OS | Fedora Linux 45 (Cloud Edition), x86_64 |
| Virtualization | KVM |
| CPU | 8 AMD EPYC vCPUs |
| Memory | 24 GiB RAM |
| Swap | 8 GiB zram |
| Disk | 300 GiB virtual disk |
| Filesystem | About 298 GiB on Btrfs, shared by `/`, `/home`, and `/var` |

`lsmem` reports 24 GiB of online memory; `free -h` reports about 23 GiB in
its `total` column. The zram swap device stores compressed pages in RAM.

To check capacity after a resize:

```bash
lscpu
lsmem --summary=only
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
df -hT /
swapon --show
```

## Development workflow

```text
Ghostty on laptop -> SSH -> tmux -> Neovim/OpenCode
```

Development tools run directly on the VPS as the non-root `dev` user.
Configuration, plugins, and authentication live in that user's home directory.
The optional [Hermes gateway](hermes/README.md) runs separately in rootless Docker.

## Configuration

- Generic clone examples use `~/.dot-files`. The live development VPS is linked
  to its existing checkout at `~/.dotfiles`.
- Neovim, tmux, Bash, Ghostty, and OpenCode configuration are tracked.
- On the VPS, `~/.config/nvim`, `~/.tmux.conf`, `~/.config/opencode`, and
  `~/.bash_profile` link into `~/.dotfiles`. `~/.bashrc` is a standalone file.
- OpenCode commands and skills are tracked under `opencode/`.
- OpenCode dependencies are ignored from Git and can be recreated with `npm ci`.

## SSH Aliases

In the laptop's `~/.ssh/config`, use `myvps-dev` for the development account
and `myvps-root` for administration.

## Native Setup

The current VPS already has the tools installed and the configuration linked.
Use the existing `~/.dotfiles` checkout when editing active configuration;
there is no need to rerun the installer for ordinary edits.

On a fresh Fedora installation, run as a non-root user with `sudo` access:

```bash
cd ~/.dot-files
bash setup-native.sh
```

- `--skip-packages` skips system packages and the OpenCode and Prettier
  installation steps. Use it if those prerequisites are already installed.
  The development VPS's `dev` account is not in `wheel`.
- `--adopt` moves conflicting home files into a timestamped directory under
  `~/.dotfiles-backup` before creating symlinks. Review existing files such as
  the VPS's standalone `~/.bashrc` before adopting them.

The full setup installs:

- Go, `goimports` and [Delve for Neovim debugging](README.md#go-debugging-in-neovim)
- Rust and Cargo
- Node.js and npm
- Python, pip, and Black
- Neovim and tmux
- Git and SSH client tools
- Compilers and common native build tools
- Pinned OpenCode V2 and Prettier (the [current VPS](OPENCODE-V2.md#contabo-vps)
  uses OpenCode installed via Bun)
- tree-sitter-cli and the configured language parsers
- TPM and the pinned Neovim plugins

Verify the installation:

```bash
id
command -v go rustc cargo node npm python3 nvim tmux opencode
go version
rustc --version
node --version
python3 --version
nvim --version | head -1
```

On the first Neovim launch, Mason may download the configured language servers. The configured LSPs are TypeScript, Lua, Rust, Python, Go, C/C++, and C#.

## Ghostty Terminfo

Ghostty identifies itself as `xterm-ghostty`. Install that terminal definition once from the local Ghostty terminal so tmux and other terminal programs on the VPS can recognize it:

```bash
infocmp -x xterm-ghostty | ssh myvps-dev 'tic -x -'
```

Verify it on the VPS:

```bash
ssh myvps-dev 'TERM=xterm-ghostty infocmp xterm-ghostty >/dev/null && printf "%s\n" "Ghostty terminfo is installed"'
```

## Daily Workflow

Start or reattach to the persistent tmux session on the VPS:

```bash
tmux new-session -A -s main
```

From the laptop, the one-command entry point is:

```bash
ssh -t myvps-dev 'tmux new-session -A -s main'
```

Inside tmux, work from the project directory. To edit the VPS's active dotfiles:

```bash
cd ~/.dotfiles
nvim
```

After changing the linked tmux configuration, reload it with `Prefix r`
(`Ctrl-b`, then `r`). See the [tmux status bar](tmux/tmux-cheatsheet.md#your-plugins)
for CPU, memory, and filesystem usage.

## OpenCode Authentication

Authentication is not tracked in Git. Run `opencode` as `dev` and use its `/connect` command. Native setup stores the resulting authentication state in the normal `dev` home directory.

For ChatGPT device login, run `opencode auth login openai --method chatgpt-headless`.
The upgraded environment is accessed through `ssh myvps-dev`. See
[OPENCODE-V2.md](OPENCODE-V2.md) for the migration record and Neovim ACP integration.

## GitHub Access

The VPS should use a separate SSH key for GitHub rather than copying the laptop or root private key. Add only the public key to the repository's GitHub deploy keys. Keep the deploy key read-only unless pushing from the VPS is explicitly required.

## Optional Docker Files

The root-level `Containerfile` and `compose.yaml` are for an optional
containerized development environment and are not required by `setup-native.sh`.
For the separate gateway and its integrations, see the [Hermes guide](hermes/README.md).

To stop the optional development stack, run this from the checkout used to start it:

```bash
docker compose stop
```

Do not use `docker compose down -v` unless deleting the old container home volume and its persisted state is intentional.
