import { Plugin } from "@opencode/plugin/tui"
import { notifyTmux } from "./notify.mjs"

export default Plugin.define({
  id: "dotfiles.tmux-notify",
  setup(context) {
    if (!process.env.TMUX || !process.env.TMUX_PANE) return

    // Track this TUI's runs even if the user changes OpenCode tabs mid-run.
    // The server broadcasts events to other TUIs, so do not notify for all events.
    const running = new Set<string>()
    const current = (sessionID: string) => {
      const route = context.ui.router.current()
      return route.type === "session" && route.sessionID === sessionID
    }
    const start = context.data.on("session.execution.started", (event) => {
      if (current(event.data.sessionID)) running.add(event.data.sessionID)
    })
    const done = context.data.on("session.execution.succeeded", (event) => {
      const sessionID = event.data.sessionID
      const owned = running.delete(sessionID) || current(sessionID)
      const session = context.data.session.get(sessionID)
      if (!owned || session?.parentID) return
      void notifyTmux(session?.title || sessionID).catch((error) => {
        context.ui.toast.show({
          message: `tmux notification failed: ${error.message}`,
          variant: "error",
        })
      })
    })
    const failed = context.data.on("session.execution.failed", (event) => {
      running.delete(event.data.sessionID)
    })
    const interrupted = context.data.on("session.execution.interrupted", (event) => {
      running.delete(event.data.sessionID)
    })
    return () => {
      start()
      done()
      failed()
      interrupted()
    }
  },
})
