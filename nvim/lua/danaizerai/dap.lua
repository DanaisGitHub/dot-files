local M = {}

function M.setup()
  local dap = require('dap')
  local dapgo = require('dap-go')
  local dapui = require('dapui')

  dapgo.setup({
    dap_configurations = {
      {
        type = 'go',
        name = 'Debug module (arguments)',
        request = 'launch',
        program = '.',
        dlvCwd = function()
          return vim.fs.root(0, 'go.mod') or vim.fn.expand('%:p:h')
        end,
        args = dapgo.get_arguments,
        outputMode = 'remote',
      },
    },
  })

  dapui.setup()
  dap.listeners.on_session.dapui = function(_, session)
    if session then
      dapui.open()
    else
      dapui.close()
    end
  end

  local function map(key, action, description)
    vim.keymap.set('n', '<leader>b' .. key, action, { desc = description })
  end

  map('b', dap.toggle_breakpoint, 'Toggle breakpoint')
  map('c', dap.continue, 'Start or continue debugging')
  map('n', dap.step_over, 'Step over')
  map('i', dap.step_into, 'Step into')
  map('o', dap.step_out, 'Step out')
  map('e', dapui.eval, 'Inspect expression under cursor')
  map('s', function()
    dapui.float_element('stacks', { enter = true })
  end, 'Show goroutines and call stacks')
  map('u', dapui.toggle, 'Toggle debugger panels')
  map('t', function()
    if vim.bo.filetype ~= 'go' or not vim.api.nvim_buf_get_name(0):match('_test%.go$') then
      vim.notify('Place the cursor in a Go test in a _test.go file', vim.log.levels.WARN)
      return
    end
    -- Build from the test package even when Neovim was opened above go.mod.
    dapgo.debug_test({ program = '.', dlvCwd = vim.fn.expand('%:p:h') })
  end, 'Debug nearest Go test')
  map('l', dap.run_last, 'Repeat last debug session')
  map('q', dap.terminate, 'Stop debugging')
end

return M
