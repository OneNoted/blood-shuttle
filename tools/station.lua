local cwd = assert(vim.uv.cwd())
local root = cwd .. '/build/station'
vim.bo.swapfile = false
vim.api.nvim_buf_set_name(0, root .. '/live.jsonc')
vim.api.nvim_buf_set_lines(0, 0, -1, false, { '["🌱",1]' })
local capabilities = vim.lsp.protocol.make_client_capabilities()
capabilities.workspace.workspaceEdit.documentChanges = true
local id = assert(vim.lsp.start({
  name = 'station',
  cmd = { 'transfusion', 'run', '--', 'style.json' },
  cmd_cwd = root,
  root_dir = root,
  capabilities = capabilities,
  flags = { debounce_text_changes = 40 },
}))
local client = assert(vim.lsp.get_client_by_id(id))
assert(vim.wait(6000, function() return client.initialized end))
local function request(method, extra)
  extra.textDocument = vim.lsp.util.make_text_document_params(0)
  local reply, why = client:request_sync('textDocument/' .. method, extra, 4000, 0)
  assert(reply, why)
  assert(not reply.err, vim.inspect(reply.err))
  return reply.result
end
local hover = request('hover', { position = {line=0,character=6} })
assert(hover.contents.value:find('@number'))
local edits = request('formatting', {options = {tabSize=2,insertSpaces=true}})
vim.lsp.util.apply_text_edits(edits,vim.api.nvim_get_current_buf(),'utf-16')
assert(vim.api.nvim_get_current_line() == '["🌱", 1]')
vim.api.nvim_buf_set_lines(0, 0, -1, false, { '[true' })
assert(vim.wait(4000, function() return #vim.diagnostic.get(0) == 1 end))
local point = {line=1,character=0}
local actions = request('codeAction', {
  range = {start=point,['end']=point},
  context = {diagnostics={},only={'quickfix'}},
})
assert(#actions==1,vim.inspect(actions))
vim.lsp.util.apply_workspace_edit(actions[1].edit,'utf-16')
assert(vim.api.nvim_get_current_line() == '[true]')
assert(vim.wait(4000, function() return #vim.diagnostic.get(0) == 0 end))
client:stop()
assert(vim.wait(4000, function() return client:is_stopped() end))
print('Neovim used the standalone server for hover, UTF-16 formatting and a versioned syntax fix')
