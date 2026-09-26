import { execFile } from "node:child_process"
import { promisify } from "node:util"

const exec = promisify(execFile)

export async function notifyTmux(title, { env = process.env, run = exec } = {}) {
  if (!env.TMUX || !env.TMUX_PANE) return
  // Use the TUI's socket, not the shared OpenCode service's environment.
  const socket = env.TMUX.slice(0, env.TMUX.lastIndexOf(",", env.TMUX.lastIndexOf(",") - 1))
  const tmux = (...args) => run("tmux", ["-S", socket, ...args], { timeout: 5000 })
  const { stdout: origin } = await tmux(
    "display-message", "-p", "-t", env.TMUX_PANE,
    "#{session_id}\t#{session_name}:#{window_index}.#{pane_index}",
  )
  const [sessionID, window] = origin.trim().split("\t")
  if (!sessionID || !window) return
  const { stdout } = await tmux("list-clients", "-t", sessionID, "-F", "#{client_name}")
  const text = String(title).replace(/[\x00-\x1f\x7f]/g, " ").slice(0, 160)
  for (const client of stdout.trim().split("\n").filter(Boolean)) {
    // Explicit client targeting delivers to its CURRENT window, not the source window.
    // Literal mode prevents session titles from being interpreted as tmux formats.
    await tmux("display-message", "-c", client, "-d", "10000", "-l",
      `OpenCode finished [${window}]: ${text}`)
  }
}
