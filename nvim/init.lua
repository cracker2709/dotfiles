-- bootstrap lazy.nvim, LazyVim and your plugins
if vim.fn.isdirectory("/opt/homebrew/opt/openjdk/bin") == 1 then
  vim.env.PATH = "/opt/homebrew/opt/openjdk/bin:" .. vim.env.PATH
end
require("config.lazy")
require("core")
