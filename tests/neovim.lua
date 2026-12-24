local cwd = assert(vim.uv.cwd())
local grammar = cwd .. '/examples/jsonc/jsonc.shuttle'
local style = cwd .. '/examples/jsonc/jsonc.layout.json'
vim.opt.swapfile = false

local function open(name, lines, command)
  vim.cmd.enew()
  vim.bo.buftype = 'nofile'
  vim.api.nvim_buf_set_name(0, vim.fn.tempname() .. '/' .. name)
  vim.api.nvim_buf_set_lines(0, 0, -1, false, lines)
  local id = assert(vim.lsp.start({
    name = name,
    cmd = command,
    root_dir = cwd,
    flags = { debounce_text_changes = 40 },
  }))
  local client = assert(vim.lsp.get_client_by_id(id))
  assert(vim.wait(6000, function() return client.initialized end))
  return client
end

local function request(client, method, extra)
  extra.textDocument = vim.lsp.util.make_text_document_params(0)
  local reply, why = client:request_sync('textDocument/' .. method, extra, 4000, 0)
  assert(reply, why)
  assert(not reply.err, vim.inspect(reply.err))
  return reply.result
end

local function problems(count)
  assert(vim.wait(4000, function() return #vim.diagnostic.get(0) == count end), vim.inspect(vim.diagnostic.get(0)))
  return vim.diagnostic.get(0)
end

local function close(client)
  client:stop()
  assert(vim.wait(4000, function() return client:is_stopped() end))
end

local function line(number)
  return vim.api.nvim_buf_get_lines(0, number, number + 1, false)[1]
end

local operators = vim.fn.readfile(cwd .. '/examples/operators.shuttle')
local grammars = open('operators.shuttle', operators, { cwd .. '/build/shuttle', 'serve' })
local position = { line = 2, character = 7 }
assert(request(grammars, 'hover', { position = position }).contents.value:find('%token N /\\d+/;', 1, true))
local uses = request(grammars, 'references', { position = position, context = { includeDeclaration = false } })
assert(#uses == 1 and uses[1].range.start.line == 26)
vim.lsp.util.apply_workspace_edit(request(grammars, 'rename', { position = position, newName = 'Number' }), 'utf-16')
assert(line(2) == '%token Number /\\d+/;' and line(26):find('Number'))
vim.api.nvim_buf_set_text(0, 26, 6, 26, 12, { 'Undefined' })
assert(problems(1)[1].message:lower() == "undefined symbol 'undefined'")
close(grammars)

local files = open('live.jsonc', { '["🌱",1]' }, { cwd .. '/build/shuttle', 'serve', grammar, '--style', style })
assert(request(files, 'hover', { position = { line = 0, character = 6 } }).contents.value:find('@number'))
local edits = request(files, 'formatting', { options = { tabSize = 2, insertSpaces = true } })
vim.lsp.util.apply_text_edits(edits, vim.api.nvim_get_current_buf(), 'utf-16')
assert(line(0) == '["🌱", 1]', line(0))
vim.api.nvim_buf_set_lines(0, 0, -1, false, { '[true' })
problems(1)
local point = { line = 1, character = 0 }
local actions = request(files, 'codeAction', { range = { start = point, ['end'] = point }, context = { diagnostics = {}, only = { 'quickfix' } } })
assert(#actions == 1, vim.inspect(actions))
vim.lsp.util.apply_workspace_edit(actions[1].edit, 'utf-16')
assert(line(0) == '[true]')
problems(0)
close(files)
print('ok: Neovim renames, formats and repairs through both servers')
