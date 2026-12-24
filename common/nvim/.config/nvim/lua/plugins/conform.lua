local function lsp_format_opts(bufnr)
  if #vim.lsp.get_clients { bufnr = bufnr, name = 'oxfmt' } > 0 then
    return { lsp_format = 'prefer', name = 'oxfmt' }
  end
  return { lsp_format = 'fallback' }
end

return {
  { -- Autoformat
    'stevearc/conform.nvim',
    event = { 'BufWritePre' },
    cmd = { 'ConformInfo' },
    keys = {
      {
        '<leader>f',
        function()
          require('conform').format(vim.tbl_extend('force', { async = true }, lsp_format_opts(0)))
        end,
        mode = '',
        desc = 'Format buffer',
      },
    },
    opts = {
      notify_on_error = false,
      format_on_save = function(bufnr)
        -- Skip format-on-save entirely for these filetypes. c/cpp have no well
        -- standardized coding style; vue is opted out on purpose (see the
        -- commented-out vue formatter below). java has no formatter here, so
        -- the fallback would be jdtls, whose Eclipse default style rewrites
        -- code written in IntelliJ's; <leader>f still formats on demand. gsp has
        -- no formatter either, and the fallback would be the html server, which
        -- knows nothing of GSP tags and scriptlets.
        local disable_filetypes = { c = true, cpp = true, vue = true, java = true, gsp = true }
        if disable_filetypes[vim.bo[bufnr].filetype] then
          return nil
        else
          return vim.tbl_extend('force', { timeout_ms = 500 }, lsp_format_opts(bufnr))
        end
      end,
      formatters_by_ft = {
        lua = { 'stylua' },
        -- Conform can also run multiple formatters sequentially
        python = { 'isort', 'black' },
        --
        -- You can use 'stop_after_first' to run the first available formatter from the list
        javascript = { 'prettierd', 'prettier', stop_after_first = true },
        typescript = { 'prettierd', 'prettier', stop_after_first = true },
        javascriptreact = { 'prettierd', 'prettier', stop_after_first = true },
        typescriptreact = { 'prettierd', 'prettier', stop_after_first = true },
        -- vue = { 'prettierd', 'prettier', stop_after_first = true },
        json = { 'prettierd', 'prettier', stop_after_first = true },
        jsonc = { 'prettierd', 'prettier', stop_after_first = true },
        html = { 'prettierd', 'prettier', stop_after_first = true },
        astro = { 'prettierd', 'prettier', stop_after_first = true },
        svelte = { 'prettierd', 'prettier', stop_after_first = true },
        dockerfile = { 'dockerfmt' },
        css = { 'prettierd', 'prettier', stop_after_first = true },
        toml = { 'tombi' },
        http = { 'injected' },
        markdown = { 'injected', 'markdownlint' },
        hyprlang = { 'beautysh' },
        yaml = { 'prettierd', 'prettier', stop_after_first = true },
      },
    },
  },
}
-- vim: ts=2 sts=2 sw=2 et
