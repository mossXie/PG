extends Control

## HUD 底部快捷栏方格：独立 5 格，可点击使用，可与背包/其它快捷栏格拖拽。
## 标识同样使用名称末字 + 分类色 + 数量。

const CELL_SIZE := Vector2(44.0, 44.0)
const TILE_VIEW := preload("res://modules/inventory/item_tile_view.gd")

var slot_index: int = 0
var _hover: bool = false
var _press_pos: Vector2 = Vector2.ZERO
var _pressed: bool = false
var _dragging: bool = false

func _ready() -> void:
	custom_minimum_size = CELL_SIZE
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_NONE
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	mouse_entered.connect(_on_mouse_entered)
	mouse_exited.connect(_on_mouse_exited)
	refresh()

func _on_mouse_entered() -> void:
	_hover = true
	queue_redraw()

func _on_mouse_exited() -> void:
	_hover = false
	queue_redraw()

func refresh() -> void:
	var slot: Dictionary = InventoryManager.get_quickbar_cell(slot_index)
	if slot.is_empty():
		tooltip_text = "快捷栏 %d（空）\n把背包方格拖到这里" % (slot_index + 1)
	else:
		var data := ItemDB.get_item(String(slot.get("id", "")))
		tooltip_text = "%s\n%s / %s\n点击或按 %d 使用；可拖回背包" % [
			InventoryManager.get_display_name_for_slot(slot),
			String(data.get("category_name", "")),
			String(data.get("subcategory", "")),
			slot_index + 1,
		]
	queue_redraw()

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_pressed = true
			_dragging = false
			_press_pos = event.position
		else:
			var was_click: bool = _pressed and not _dragging and event.position.distance_to(_press_pos) <= 6.0
			_pressed = false
			_dragging = false
			if was_click:
				InventoryManager.use_quickbar(slot_index)
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT and event.pressed:
		var inventory_panel := get_tree().get_first_node_in_group("inventory_panel")
		if not InventoryManager.get_quickbar_cell(slot_index).is_empty() \
				and inventory_panel != null and inventory_panel.visible \
				and inventory_panel.has_method("show_item_context_menu"):
			inventory_panel.call("show_item_context_menu", "quickbar", slot_index, event.global_position)
		accept_event()

func _get_drag_data(_at_position: Vector2):
	var slot: Dictionary = InventoryManager.get_quickbar_cell(slot_index)
	if slot.is_empty():
		return null
	_dragging = true
	_pressed = false
	var preview: Control = _make_drag_preview(slot)
	var drag_layer = get_tree().get_first_node_in_group("drag_preview_layer")
	if drag_layer != null and drag_layer.has_method("show_preview"):
		drag_layer.call("show_preview", preview)
	else:
		set_drag_preview(preview)
	return {
		"source": "quickbar",
		"slot_index": slot_index,
		"quickbar_index": slot_index,
		"item_id": String(slot.get("id", "")),
		"count": int(slot.get("count", 1)),
	}

func _make_drag_preview(slot: Dictionary) -> Control:
	var preview := PanelContainer.new()
	preview.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.06, 0.055, 0.05, 0.94)
	style.border_color = Color(0.65, 0.55, 0.38, 0.95)
	style.set_border_width_all(1)
	style.content_margin_left = 8.0
	style.content_margin_right = 8.0
	style.content_margin_top = 3.0
	style.content_margin_bottom = 3.0
	preview.add_theme_stylebox_override("panel", style)
	var vbox := VBoxContainer.new()
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_theme_constant_override("separation", 2)
	preview.add_child(vbox)
	var tile = TILE_VIEW.new()
	tile.custom_minimum_size = Vector2(44.0, 44.0)
	tile.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tile.call("set_slot_data", slot)
	vbox.add_child(tile)
	var label := Label.new()
	label.text = InventoryManager.get_display_name_for_slot(slot)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size", 12)
	label.add_theme_color_override("font_color", Color(0.92, 0.86, 0.72))
	vbox.add_child(label)
	return preview

func _can_drop_data(_at_position: Vector2, data) -> bool:
	if not (data is Dictionary):
		return false
	var source: String = String(data.get("source", ""))
	if source == "quickbar" and int(data.get("quickbar_index", data.get("slot_index", -1))) == slot_index:
		return false
	return source == "backpack" or source == "quickbar"

func _drop_data(_at_position: Vector2, data) -> void:
	if not (data is Dictionary):
		return
	_dragging = false
	var source: String = String(data.get("source", ""))
	if source == "backpack":
		InventoryManager.move_between_containers("backpack", int(data.get("slot_index", -1)), "quickbar", slot_index)
	elif source == "quickbar":
		InventoryManager.move_between_containers("quickbar", int(data.get("quickbar_index", data.get("slot_index", -1))), "quickbar", slot_index)

func _draw() -> void:
	var rect := Rect2(Vector2.ZERO, size)
	var slot: Dictionary = InventoryManager.get_quickbar_cell(slot_index)
	var font := get_theme_font("font")
	var border := Color(0.30, 0.27, 0.21, 0.9)
	if _hover:
		border = Color(0.62, 0.54, 0.4, 0.95)
	if slot.is_empty():
		draw_rect(rect, Color(0.045, 0.04, 0.035, 0.88))
	else:
		var item_id: String = String(slot.get("id", ""))
		var tint: Color = ItemDB.get_category_color(item_id)
		draw_rect(rect, Color(tint.r * 0.28 + 0.035, tint.g * 0.28 + 0.035, tint.b * 0.28 + 0.03, 0.95))
		draw_rect(Rect2(0.0, 0.0, size.x, 2.0), tint)
		var icon_tex: Texture2D = ItemDB.get_icon_texture(item_id)
		if icon_tex != null:
			var icon_size := 30.0
			draw_texture_rect(icon_tex, Rect2((size.x - icon_size) * 0.5, 3.0, icon_size, icon_size), false)
		elif font != null:
			var glyph: String = ItemDB.get_short_label(item_id)
			var glyph_size := 19
			var glyph_text_size: Vector2 = font.get_string_size(glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size)
			var glyph_pos := Vector2(
				(size.x - glyph_text_size.x) * 0.5,
				(size.y + font.get_ascent(glyph_size) - font.get_descent(glyph_size)) * 0.5 + 1.0
			)
			draw_string(font, glyph_pos + Vector2(1.0, 1.0), glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size, Color(0.0, 0.0, 0.0, 0.75))
			draw_string(font, glyph_pos, glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size, Color(0.94, 0.89, 0.76))
		if font != null:
			var count_text := ""
			if String(ItemDB.get_item(item_id).get("use_action", "")) == "drink_flask":
				count_text = "%d/%d" % [int(slot.get("portions", 0)), int(ItemDB.get_item(item_id).get("container_capacity", 3))]
			elif int(slot.get("count", 1)) > 1:
				count_text = str(int(slot.get("count", 1)))
			if count_text != "":
				var has_durability: bool = float(ItemDB.get_item(item_id).get("durability_max", 0.0)) > 0.0
				var count_size := 9
				var count_text_size: Vector2 = font.get_string_size(count_text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, count_size)
				var count_pos := Vector2(size.x - count_text_size.x - 3.0, size.y - (7.0 if has_durability else 3.0))
				draw_string(font, count_pos + Vector2(1.0, 1.0), count_text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, count_size, Color(0.0, 0.0, 0.0, 0.9))
				draw_string(font, count_pos, count_text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, count_size, Color(0.95, 0.88, 0.68))
		var durability_max: float = float(ItemDB.get_item(item_id).get("durability_max", 0.0))
		if durability_max > 0.0:
			var ratio: float = clampf(float(slot.get("durability", durability_max)) / maxf(1.0, durability_max), 0.0, 1.0)
			var bar_color := Color(0.45, 0.66, 0.32, 1.0)
			if ratio < 0.4:
				bar_color = Color(0.78, 0.28, 0.22, 1.0)
			elif ratio < 0.7:
				bar_color = Color(0.78, 0.62, 0.28, 1.0)
			draw_rect(Rect2(3.0, size.y - 4.5, size.x - 6.0, 3.0), Color(0.06, 0.05, 0.04, 0.9))
			draw_rect(Rect2(3.0, size.y - 4.5, (size.x - 6.0) * ratio, 3.0), bar_color)
	if font != null:
		var key_text := str(slot_index + 1)
		draw_string(font, Vector2(3.5, 12.0), key_text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, 10, Color(0.85, 0.78, 0.6, 0.95))
	draw_rect(Rect2(0.5, 0.5, size.x - 1.0, size.y - 1.0), border, false, 1.0)
