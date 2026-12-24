return {
  {
    "mfussenegger/nvim-lint",
    opts = function(_, opts)
      opts.linters_by_ft.markdown = {}
    end,
  },
  {
    "stevearc/conform.nvim",
    opts = function(_, opts)
      opts.formatters_by_ft.markdown = vim.tbl_filter(function(name)
        return name ~= "markdownlint-cli2"
      end, opts.formatters_by_ft.markdown or {})
    end,
  },
}
