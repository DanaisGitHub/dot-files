# Suggested dotfile improvements

| Priority | Improvement | How to verify it |
| --- | --- | --- |
| 1 | Add a clean-install smoke test for `setup-native.sh`. An existing home can hide missing dependencies such as `goimports`. | In a disposable Fedora home, run setup twice. Confirm the links still resolve and that saving a Go file containing `fmt.Println` in Neovim adds `import "fmt"`. |
| 2 | Align the container and native tool versions. `install-opencode.sh` pins OpenCode, while `compose.yaml` defaults to `latest`; the native installer includes `tree-sitter-cli` and the container package list omits it. | Build the image and compare `opencode --version`, `nvim --version` and `tree-sitter --version` with the native setup. Restore the pinned Neovim plugins in both. |
| 3 | Move the Google Photos task state out of the reusable [browser skill](opencode/skills/browser-workflow/SKILL.md). Its local media paths and statements about past uploads describe one task on one machine. | Load the skill on another desktop. Its instructions should apply without that photo library, and the current Photos task should still have its own record of scope and approvals. |
