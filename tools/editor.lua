local cwd = assert(vim.uv.cwd())
local file = cwd .. '/examples/operators.shuttle'
vim.cmd.edit(vim.fn.fnameescape(file))
local id = assert(vim.lsp.start({
  name = 'shuttle',
  cmd = { 'mise', '-C', cwd, 'run', 'lsp' },
  root_dir = cwd,
}))
local client = assert(vim.lsp.get_client_by_id(id))
assert(vim.wait(6000, function() return client.initialized end))
local params = vim.lsp.util.make_position_params(0, 'utf-16')
params.position = { line = 2, character = 7 }
local function request(method, args)
  local reply, why = client:request_sync('textDocument/' .. method, args, 4000, 0)
  assert(reply, why)
  assert(not reply.err, vim.inspect(reply.err))
  return reply.result
end
assert(request('hover', params).contents.value == '%token N /\\d+/;')
params.context = { includeDeclaration = false }
local refs = request('references', params)
assert(#refs == 1 and refs[1].range.start.line == 26)
params.context = nil
params.newName = 'Number'
local edit = request('rename', params)
vim.lsp.util.apply_workspace_edit(edit, 'utf-16')
local function line(n)
  return vim.api.nvim_buf_get_lines(0, n, n + 1, false)[1]
end
assert(line(2) == '%token Number /\\d+/;' and line(26):find('Number'))
assert(vim.wait(4000, function()
  return request('hover', params).contents.value == line(2)
end))
vim.api.nvim_buf_set_text(0, 26, 6, 26, 12, { 'Undefined' })
assert(vim.wait(4000, function() return #vim.diagnostic.get(0) > 0 end))
local diagnostic = vim.diagnostic.get(0)[1]
assert(diagnostic.message == "Undefined symbol 'Undefined'" and diagnostic.lnum == 26)
client:stop()
assert(vim.wait(4000, function() return client:is_stopped() end))
print('Neovim applied a cross-line rename, re-queried hover and surfaced a live diagnostic')
