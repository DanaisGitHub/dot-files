import assert from "node:assert/strict"
import test from "node:test"
import { notifyTmux } from "./notify.mjs"

test("targets each attached client on the originating socket/session with literal text", async () => {
  const calls = []
  const run = async (command, args) => {
    assert.equal(command, "tmux")
    calls.push(args)
    if (args[2] === "list-clients") return { stdout: "/dev/pts/4\n/dev/pts/7\n" }
    if (args.includes("-p")) return { stdout: "$2\twork:3.1\n" }
    return { stdout: "" }
  }
  await notifyTmux("Title #{session_name}\nwith $(shell)", {
    env: { TMUX: "/tmp/socket,with-comma,123,2", TMUX_PANE: "%8" }, run,
  })
  assert.deepEqual(calls[0], ["-S", "/tmp/socket,with-comma", "display-message", "-p", "-t", "%8",
    "#{session_id}\t#{session_name}:#{window_index}.#{pane_index}"])
  assert.deepEqual(calls[1], ["-S", "/tmp/socket,with-comma", "list-clients", "-t", "$2", "-F", "#{client_name}"])
  for (const [index, client] of ["/dev/pts/4", "/dev/pts/7"].entries()) {
    assert.deepEqual(calls[index + 2], ["-S", "/tmp/socket,with-comma", "display-message",
      "-c", client, "-d", "10000", "-l", "OpenCode finished [work:3.1]: Title #{session_name} with $(shell)"])
  }
})

test("does nothing outside tmux", async () => {
  await notifyTmux("Done", { env: {}, run: () => assert.fail("must not spawn tmux") })
})

test("does not send a message when the originating session is detached", async () => {
  const calls = []
  await notifyTmux("Done", {
    env: { TMUX: "/tmp/socket,123,2", TMUX_PANE: "%8" },
    run: async (_, args) => {
      calls.push(args)
      return { stdout: args.includes("-p") ? "$2\twork:3.1\n" : "" }
    },
  })
  assert.equal(calls.length, 2)
})
