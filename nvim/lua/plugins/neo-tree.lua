return {
  {
    "nvim-neo-tree/neo-tree.nvim",
    opts = {
      filesystem = {
        filtered_items = {
          hide_dotfiles = false,
          hide_gitignored = false, -- Changez en 'true' si vous voulez continuer à masquer les fichiers ignorés par git
        },
      },
    },
  },
}
