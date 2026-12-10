# Setup notes

Track shared dotfile decisions and changes specific to each machine.

## Shared setup

### Neovim

- **Decision (2026-12-10):** Keep Neovim's registers separate from the system clipboard. Plain `y` and `p` stay inside Neovim, and deletes like `db` don't overwrite the system clipboard.
- Use `Space y` to copy to the system clipboard, `"+p` to paste from it, and `Space p` to paste it over a selection. Use `Space d` only when you want to discard text without updating Neovim's registers either.

### tmux

### Shell

### Ghostty

### OpenCode

## Per-machine notes

### Work laptop

### Fedora VPS
