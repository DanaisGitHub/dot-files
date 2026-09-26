# OpenCode completion notifications in tmux

OpenCode V2 CLI-only plugin, enabled in `../../cli.json`. Restart the OpenCode
TUI after installing it. No npm install or Ghostty configuration is required;
OpenCode supplies `@opencode/plugin/tui` at runtime.

When a top-level agent turn succeeds, every attached client in the originating
tmux session receives a ten-second status-line message, regardless of its active
window. The message includes the source session/window/pane and OpenCode title.
Normal tmux key presses may dismiss it early; `tmux show-messages` shows history.

Runs started in the current OpenCode tab remain tracked when switching tabs.
Subagent completions, failed/interrupted runs, and other TUIs' unrelated sessions
do not trigger success messages. Outside tmux the plugin does nothing. Detached
clients do not receive deferred notifications on reattachment.

Test the delivery helper from a shell inside tmux:

```sh
node --input-type=module -e 'import(process.env.HOME + "/.config/opencode/tui-plugins/tmux-notify/notify.mjs").then(m => m.notifyTmux("Delivery test"))'
```

Run automated delivery tests:

```sh
node --test ~/.config/opencode/tui-plugins/tmux-notify/notify.test.mjs
```
