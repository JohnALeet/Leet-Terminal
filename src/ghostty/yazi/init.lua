-- Dividers that are easy to grab: 3 columns wide instead of 1, with a green
-- handle and a resize icon in the middle. Yazi itself does the resizing (Rail:drag).
local new = Rail.new
function Rail:new(id, area, chunks)
	local me = new(self, id, area, chunks)
	me._line = area
	if area.w > 0 and area.x > 0 then
		me._area = area { x = area.x - 1, w = 3 }
	end
	return me
end

local hovered = nil

function Rail:redraw()
	local a = self._line
	if a.w == 0 or a.h == 0 then
		return {}
	end
	local h = math.min(7, a.h)
	local color = hovered == self._id and "#a3dd97" or "#58c142"
	return {
		ui.Bar(ui.Edge.LEFT):area(a):symbol("│"):style(ui.Style():fg("#5a5a5a")),
		ui.Bar(ui.Edge.LEFT):area(a { y = a.y + (a.h - h) // 2, h = h }):symbol("┃"):style(ui.Style():fg(color)),
		ui.Text(self._area.w == 3 and " ↔ " or "↔"):area(self._area { y = a.y + a.h // 2, h = 1 }):style(ui.Style():fg("#111111"):bg(color):bold()),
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
