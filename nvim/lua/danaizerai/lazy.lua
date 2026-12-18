-- Install lazy.nvim automatically
local lazypath = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"
if not vim.loop.fs_stat(lazypath) then
  vim.fn.system({
    "git", "clone", "--filter=blob:none",
    "https://github.com/folke/lazy.nvim.git",
    "--branch=stable",
    lazypath,
  })
end
vim.opt.rtp:prepend(lazypath)

-- The pinned opencode.nvim integration uses the V1 server API. For V2,
-- retain a terminal toggle without calling its incompatible HTTP endpoints.
local opencode_v2 = vim.fn.executable("opencode") == 1
  and vim.fn.system({ "opencode", "--version" }):match("opencode v2%.") ~= nil
if opencode_v2 then
  vim.o.autoread = true
  vim.keymap.set({ "n", "t" }, "<C-.>", function()
    require("snacks").terminal.toggle("opencode")
  end, { desc = "Toggle OpenCode V2" })
end

-- Plugin list
require("lazy").setup({
  -- Telescope (fuzzy finder)
  {
    'nvim-telescope/telescope.nvim',
    dependencies = { 'nvim-lua/plenary.nvim' }
  },

  -- Color scheme
  {
    'rose-pine/neovim',
    name = 'rose-pine',
    lazy = false,
    priority = 10000,
    config = function()
      vim.cmd('colorscheme rose-pine')
    end
  },

  -- Treesitter (better syntax highlighting)
  {
    'nvim-treesitter/nvim-treesitter',
    lazy = false,
    build = ':TSUpdate',
    config = function()
      require("danaizerai.treesitter").setup()
    end,
  },

  {
    'MeanderingProgrammer/render-markdown.nvim',
    ft = 'markdown',
    dependencies = { 'nvim-treesitter/nvim-treesitter' },
    opts = {},
  },

  -- Harpoon (quick file navigation)
  {
    'ThePrimeagen/harpoon',
    branch = 'harpoon2',
    dependencies = { 'nvim-lua/plenary.nvim' }
  },

  -- Undotree (visual undo history)
  'mbbill/undotree',

  -- Fugitive (git)
  'tpope/vim-fugitive',

  -- Gitsigns (changed-line signs; preview, stage or reset single hunks)
  {
    'lewis6991/gitsigns.nvim',
    event = { 'BufReadPre', 'BufNewFile' },
    opts = {
      on_attach = function(bufnr)
        local gitsigns = require('gitsigns')
        local function map(lhs, rhs, desc)
          vim.keymap.set('n', lhs, rhs, { buffer = bufnr, desc = desc })
        end
        map(']h', function() gitsigns.nav_hunk('next') end, 'Next changed hunk')
        map('[h', function() gitsigns.nav_hunk('prev') end, 'Previous changed hunk')
        map('<leader>hp', gitsigns.preview_hunk, 'Preview hunk')
        map('<leader>hs', gitsigns.stage_hunk, 'Stage or unstage hunk')
        map('<leader>hr', gitsigns.reset_hunk, 'Reset hunk')
        map('<leader>hb', function() gitsigns.blame_line({ full = true }) end, 'Blame line')
      end,
    },
  },

  -- Diffview (review every changed file in one tab)
  {
    'sindrets/diffview.nvim',
    cmd = { 'DiffviewOpen', 'DiffviewFileHistory', 'DiffviewClose' },
    keys = {
      { '<leader>gd', '<cmd>DiffviewOpen<cr>', desc = 'Review uncommitted changes' },
      { '<leader>gh', '<cmd>DiffviewFileHistory %<cr>', desc = 'History of this file' },
      { '<leader>gq', '<cmd>DiffviewClose<cr>', desc = 'Close diff view' },
    },
  },

  -- LSP
  {
    'neovim/nvim-lspconfig',
    dependencies = {
      'williamboman/mason.nvim',
      'williamboman/mason-lspconfig.nvim',
      'hrsh7th/nvim-cmp',
      'hrsh7th/cmp-nvim-lsp',
      'L3MON4D3/LuaSnip',
    },
  },

  -- Go debugging
  {
    'mfussenegger/nvim-dap',
    ft = 'go',
    dependencies = {
      'leoluz/nvim-dap-go',
      'rcarriga/nvim-dap-ui',
      'nvim-neotest/nvim-nio',
    },
    config = function()
      require('danaizerai.dap').setup()
    end,
  },

  -- Conform (formatter)
  {
    'stevearc/conform.nvim',
    event = 'BufWritePre',
    opts = {
      formatters_by_ft = {
        lua = { 'stylua' },
        python = { 'black' },
        javascript = { 'prettier' },
        typescript = { 'prettier' },
        go = { 'goimports' },
        rust = { 'rustfmt' },
        c = { 'clang-format' },
        cpp = { 'clang-format' },
      },
      format_on_save = {
        timeout_ms = 500,
        lsp_fallback = true,
      },
    },
  },

  -- snacks.nvim
  {
    "folke/snacks.nvim",
    priority = 1000,
    lazy = false,
    opts = {
      bigfile    = { enabled = false },
      dashboard  = { enabled = false },
      explorer   = { enabled = false },
      image      = { enabled = false },
      gh         = { enabled = false },
      notifier   = { enabled = true },
      quickfile  = { enabled = false },
      scope      = { enabled = false },
      scroll     = { enabled = false },
      statuscolumn = { enabled = false },
      words      = { enabled = false },
      input = {},
      picker = not opencode_v2 and {
        actions = {
          opencode_send = function(...) return require("opencode").snacks_picker_send(...) end,
        },
        win = {
          input = {
            keys = {
              ["<a-a>"] = { "opencode_send", mode = { "n", "i" } },
            },
          },
        },
      } or {},
    },
  },

  -- Native editor chat through OpenCode's supported ACP protocol.
  {
    "olimorris/codecompanion.nvim",
    tag = "v19.24.1",
    cond = opencode_v2,
    cmd = { "CodeCompanionChat", "CodeCompanionActions", "CodeCompanionCodeReview" },
    dependencies = { "nvim-lua/plenary.nvim", "nvim-treesitter/nvim-treesitter" },
    opts = {
      interactions = {
        chat = {
          adapter = {
            name = "opencode",
            -- Override per machine when using another provider (e.g. work WSL).
            model = vim.env.OPENCODE_NVIM_MODEL or "openai/gpt-6-astra",
          },
        },
      },
    },
    keys = {
      { "<C-a>", "<cmd>CodeCompanionChat Toggle<cr>", mode = "n", desc = "Toggle OpenCode chat" },
      { "<C-a>", "<cmd>CodeCompanionChat Add<cr>", mode = "x", desc = "Add selection to OpenCode chat" },
      { "<C-x>", "<cmd>CodeCompanionActions<cr>", mode = { "n", "x" }, desc = "AI editor actions" },
      { "<leader>ac", "<cmd>CodeCompanionChat Toggle<cr>", mode = { "n", "x" }, desc = "Toggle OpenCode chat" },
      { "<leader>an", "<cmd>CodeCompanionChat<cr>", mode = { "n", "x" }, desc = "New OpenCode chat" },
      { "<leader>as", "<cmd>CodeCompanionChat Add<cr>", mode = "x", desc = "Add selection to OpenCode chat" },
    },
  },

  -- Retain the old integration only for machines still using V1.
  {
    'nickjvandyke/opencode.nvim',
    cond = not opencode_v2,
    version = '*',
    config = function()
      vim.g.opencode_opts = {}
      vim.o.autoread = true

      vim.keymap.set({ 'n', 'x' }, '<C-a>', function() require('opencode').ask('@this: ', { submit = true }) end, { desc = 'Ask opencode...' })
      vim.keymap.set({ 'n', 'x' }, '<C-x>', function() require('opencode').select() end, { desc = 'Execute opencode action...' })
      vim.keymap.set({ 'n', 't' }, '<C-.>', function() require('opencode').toggle() end, { desc = 'Toggle opencode' })
    end,
  },
})
