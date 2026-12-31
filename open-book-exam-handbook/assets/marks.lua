-- Set running header to chapter title; start each top-level part on a new page.
local seen = false

function Header(el)
  if el.level == 1 then
    local t = pandoc.utils.stringify(el.content)
    local pre = seen and '\\clearpage\n' or ''
    seen = true
    local esc = t:gsub('\\', '\\textbackslash{}'):gsub('([#%%&_])', '\\%1')
    return {pandoc.RawBlock('tex', pre .. '\\markboth{' .. esc .. '}{}'), el}
  end
end
