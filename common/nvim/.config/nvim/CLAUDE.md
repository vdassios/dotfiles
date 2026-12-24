# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

This directory is the `nvim` Stow package's payload (`nvim/.config/nvim/...`) and gets symlinked to `~/.config/nvim/`. The parent `../../../CLAUDE.md` covers repo-wide conventions (Stow layout, Catppuccin palette, cross-file wiring); this file covers Neovim-internal specifics.

## Architecture

Config derives from [kickstart.nvim](https://github.com/nvim-lua/kickstart.nvim), split into modules:

- `init.lua` — minimal bootstrap. Sets `<space>` as leader (both `mapleader` and `maplocalleader`), sets `vim.g.have_nerd_font = false` (so plugins fall back to unicode/empty icons), then requires in order: `options` → `keymaps` → `lazy-bootstrap` → `lazy-plugins`. Leader must be set before plugins load.
- `lua/lazy-bootstrap.lua` — clones lazy.nvim (`stable` branch) into `stdpath('data')/lazy/lazy.nvim` on first run.
- `lua/lazy-plugins.lua` — **explicit** plugin registry. Each plugin is a `require 'plugins.<name>'` line inside the `lazy.setup{...}` table. Dropping a new file into `lua/plugins/` is **not** enough — you must also add a matching `require` line here. Several entries are commented out (`tokyonight`, `kanagawa`, `which-key`, `todo-comments`, `mini`, `debug`) — these are available to re-enable but currently off.
- `lua/plugins/*.lua` — one plugin (or closely-related group) per file, each returning a lazy.nvim spec table.
- `lazy-lock.json` — pinned plugin commits. Commit it alongside any plugin version/spec change.
- `dev = { path = '~/Projects', fallback = true }` in `lazy-plugins.lua`: a spec with `dev = true` (only `grails.nvim`) loads from `~/Projects/<name>` when that checkout exists, and from GitHub otherwise. lazy leaves local `dev` plugins out of `lazy-lock.json`, so a machine without the checkout adds a `grails.nvim` entry to the lockfile; don't commit that entry.

## Tooling chain (LSP / format / lint)

Three plugins share Mason's `PATH` and together cover the "on-save" developer loop — a change in one often requires matching changes in the others.

- **LSP** (`lua/plugins/lspconfig.lua`): servers are declared in the `servers` table (currently `cssls`, `tailwindcss`, `ts_ls`, `html`, `pyright`, `vue_ls`, `astro`, `svelte`, `tombi`, `yamlls`, `lua_ls`, `oxlint`, `oxfmt`). `oxlint` and `oxfmt` attach only where nvim-lspconfig finds their config file (`.oxlintrc.json`, `.oxfmtrc.json`, …) or the tool in `package.json`, and prefer the project's `node_modules/.bin` binary over Mason's. `mason-tool-installer` auto-installs every key in `servers` plus the extras appended via `vim.list_extend(ensure_installed, {...})` (`stylua` plus the formatters and linters used by conform and nvim-lint). `mason-lspconfig` is set with `ensure_installed = {}` and `automatic_installation = false` on purpose — installs are driven by `mason-tool-installer`, not mason-lspconfig. To add an LSP: add it to `servers`, then run `:Mason` or restart. Capabilities are merged from `blink.cmp` (not nvim-cmp).
- **Formatters** (`lua/plugins/conform.lua`): `conform.nvim` runs `format_on_save` on `BufWritePre` with a 500ms timeout and `lsp_format = 'fallback'`. When the `oxfmt` server is attached, `lsp_format_opts` switches both format-on-save and `<leader>f` to `lsp_format = 'prefer'` with `name = 'oxfmt'`, so oxfmt replaces prettier in oxfmt projects. `c`, `cpp`, `vue` and `java` are opted out; for `java` the fallback would be jdtls, whose Eclipse default style rewrites IntelliJ-formatted code. `<leader>f` formats manually. Tools like `prettierd`, `stylua`, `black`, `isort`, `dockerfmt`, `markdownlint`, `beautysh`, `tombi`, `rustywind` must be on `PATH` — install via Mason (`:MasonInstall <tool>`) or add to `ensure_installed` in lspconfig.lua.
- **Linters** (`lua/plugins/lint.lua`): `nvim-lint` runs on `BufEnter`, `BufWritePost`, `InsertLeave` (modifiable buffers only). Linters by filetype: `eslint_d`, `markdownlint`, `jsonlint`, `hadolint`, `vale`. These also come from Mason. `try_lint` filters out `eslint_d` wherever nvim-lspconfig's `oxlint` `root_dir` finds a root, the same check that starts the `oxlint` server, so the two never double-report.

LSP buffer keymaps (set via the `LspAttach` autocmd in lspconfig.lua) route navigation through fzf-lua: `gd`, `gr`, `gi`, `gO`, `gW`, `grt` all use `fzf-lua` pickers, not the builtin quickfix. `grn` = rename, `gra` = code action, `<leader>th` = toggle inlay hints.

### Java, Groovy and Grails

- **Java** (`lua/plugins/java.lua`): jdtls through [nvim-java](https://github.com/nvim-java/nvim-java), which downloads jdtls and the JDK it runs on. jdtls is not installed through Mason, so it is **not** in `servers`. Settings go in both `settings` and `init_options.settings`: jdtls reads the Gradle import settings only at startup. The Gradle import runs on `$JAVA_HOME` (the project's JDK via SDKMAN auto-env); runtimes come from `~/.sdkman/candidates/java/*`. `gradle/jdtls.init.gradle` is passed to every import: it fixes source layouts JDT rejects (Grails' shared and nested source folders), moves Eclipse output to `build/jdtls/`, keeps `.groovy` files out of it, and adds `build/classes/groovy/main` as an exported library so Java resolves Groovy classes. Those types refresh on each Gradle build, and `gd` on one opens the decompiled class. spring-boot tools are off: spring-boot.nvim starts its server on `$JAVA_HOME` with `-XX:+UseZGC`, which JDK 11 rejects.
- **Groovy, Grails and GSP** (`lua/plugins/grails.lua`): [grails.nvim](https://github.com/vdassios/grails.nvim), loaded from the `~/Projects/grails.nvim` dev checkout when present. It is a dependency of nvim-treesitter so its `gsp` parser registration runs before `ensure_installed` installs it. `vim.lsp.enable { 'grails', 'grails_ls' }` starts two servers whose configs the plugin ships, so neither is in `servers` or Mason:
  - `grails_ls`: [grails-language-server](https://github.com/vdassios/grails-language-server) on `groovy` and `gsp` buffers of a Gradle build (diagnostics, completion, hover, definition with the project's own Groovy and Grails). It reads the Gradle model itself; no classpath helper. It runs on `$JAVA_HOME/bin/java`, which must be the project's JDK (SDKMAN auto-env, as for jdtls): Groovy 2.5 cannot read JDK 16+ class files. `vim.g.grails_ls = { java = ..., jar = ... }` overrides. The jar comes from `:GrailsInstallServer` (into `stdpath('data')/grails.nvim/`); until it exists the client does not start and says so once. Its config sends `trusted = true`: the server runs the project's Gradle build and AST transformations.
  - `grails`: grails.nvim's in-process Lua server (go to definition from views, controllers and tags); it leaves definition to `grails_ls` in buffers where that server reports the project ready.

## Search / pickers

`fzf-lua` is the sole picker (telescope was removed in `1f24d18`). Semicolon-prefixed keys are the primary bindings: `;f` files, `;r` live grep (hidden + 4096 max cols), `;t` help, `;e` workspace diagnostics, `;q` quickfix, `;s` treesitter symbols, `;g` repo commits, `;G` current-buffer commits, `;;` resume. `<leader>s*` is the secondary namespace (`sk`, `ss`, `sw`, `s.`, `sn`). `<leader><leader>` = buffers, `<leader>/` = fuzzy-in-current-buffer.

## Style

`.stylua.toml` pins: 2-space indent, 160-column line, `AutoPreferSingle` quotes, `call_parentheses = "None"` (so `require 'foo'` without parens is the canonical form — stylua will strip them). When editing Lua here, follow that style or `stylua` will rewrite on save.

## Common commands

- `:Lazy` — plugin manager UI; `:Lazy update` to update, `:Lazy sync` to install missing.
- `:Mason` — LSP/tool installer UI; `:MasonInstall <tool>` for one-offs.
- `:checkhealth` — kickstart includes `lua/plugins/health.lua`; run after changes to verify.
- `:ConformInfo` — inspect which formatter will run for the current buffer.
- `:GrailsReloadProject` — `grails_ls` re-resolves the Gradle project after a dependency change; `:GrailsDownloadSources` — fetch missing library sources jars; `:GrailsInstallServer` — download the newest server release; `:GrailsAlternate` — jump between a controller action, its view, and the domain/controller/service of the same name.
- `<leader>f` — format current buffer; `<leader>d` — line diagnostic float; `<leader>q` — diagnostics → loclist.
