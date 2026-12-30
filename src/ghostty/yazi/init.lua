-- Dividers that are easy to grab: 3 columns wide instead of 1, with a
-- handle in the theme's colour and a resize icon in the middle. Yazi itself does the resizing (Rail:drag).
local new = Rail.new
function Rail:new(id, area, chunks)
	local me = new(self, id, area, chunks)
	me._line = area
	if area.w > 0 and area.x > 0 then
		me._area = area { x = area.x - 1, w = 3 }
	end
	return me
end

-- The colour that leet theme wrote ("88 193 66"), a lighter one for under the pointer, and dark or light for the icon.
local main, lit, ink = "#58c142", "#a3dd97", "#111111"
local f = io.open((os.getenv("HOME") or "") .. "/.config/ghostty/accent")
if f then
	local r, g, b = (f:read("a") or ""):match("(%d+) (%d+) (%d+)")
	f:close()
	if r then
		r, g, b = tonumber(r), tonumber(g), tonumber(b)
		local half = function(c) return (c + 255) // 2 end
		main, lit = string.format("#%02x%02x%02x", r, g, b), string.format("#%02x%02x%02x", half(r), half(g), half(b))
		ink = 0.299 * r + 0.587 * g + 0.114 * b < 120 and "#ffffff" or "#111111"
	end
end

local hovered = nil

function Rail:redraw()
	local a = self._line
	if a.w == 0 or a.h == 0 then
		return {}
	end
	local h = math.min(7, a.h)
	local color = hovered == self._id and lit or main
	return {
		ui.Bar(ui.Edge.LEFT):area(a):symbol("│"):style(ui.Style():fg("#5a5a5a")),
		ui.Bar(ui.Edge.LEFT):area(a { y = a.y + (a.h - h) // 2, h = h }):symbol("┃"):style(ui.Style():fg(color)),
		ui.Text(self._area.w == 3 and " ↔ " or "↔"):area(self._area { y = a.y + a.h // 2, h = 1 }):style(ui.Style():fg(hovered == self._id and "#111111" or ink):bg(color):bold()),
	}
end

-- Over a divider the mouse pointer becomes the resize arrow (OSC 22).
function Root:move(event)
	local c = ya.child_at(ui.Rect { x = event.x, y = event.y }, self:reflow())
	local id = c and (c._id == "rail-left" or c._id == "rail-right") and c._id or nil
	if id ~= hovered then
		hovered = id
		io.stdout:write("\27]22;" .. (id and "ew-resize" or "default") .. "\27\\")
		io.stdout:flush()
		ui.render()
	end
end
