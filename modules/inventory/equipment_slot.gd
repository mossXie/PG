extends Control

## 装备栏方格：空时显示槽位短标签（头/身/手/腿/脚等），有装备时显示物品标识与耐久条。
## 支持从背包/快捷栏拖入装备，也支持把装备拖回背包。

const TILE_VIEW := preload("res://modules/inventory/item_tile_view.gd")

var equip_slot_id: String = ""
var panel: Control = null
var compact: bool = false
var active: bool = false
var _hover: bool = false

func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_NONE
	mouse_entered.connect(_on_mouse_entered)
	mouse_exited.connect(_on_mouse_exited)
	if equip_slot_id != "":
		refresh()

func _on_mouse_entered() -> void:
	_hover = true
	queue_redraw()

func _on_mouse_exited() -> void:
	_hover = false
	queue_redraw()

func _slot_def() -> Dictionary:
	return InventoryManager.find_equipment_def(equip_slot_id)

func refresh() -> void:
	var def := _slot_def()
	if def.is_empty():
		return
	var slot: Dictionary = InventoryManager.get_equipment_slot(equip_slot_id)
	if slot.is_empty():
		tooltip_text = "装备栏：%s\n把合适的服饰/装具拖到这里" % String(def.get("name", equip_slot_id))
		mouse_default_cursor_shape = Control.CURSOR_ARROW
	else:
		var data := ItemDB.get_item(String(slot.get("id", "")))
		var durability_text := ""
		if float(data.get("durability_max", 0.0)) > 0.0:
			durability_text = "\n耐久 %d / %d" % [int(round(float(slot.get("durability", data.get("durability_max", 0.0))))), int(data.get("durability_max", 0.0))]
		var defense: int = InventoryManager.get_item_defense(String(slot.get("id", "")))
		var defense_text := ""
		if defense > 0:
			defense_text = "\n防御 %d（%s）" % [defense, String(data.get("stats", {}).get("protection", ""))]
		var weapon_text := ""
		if InventoryManager.is_firearm_item(String(slot.get("id", ""))):
			weapon_text += "\n枪膛：%s" % ("已装填" if bool(slot.get("loaded", true)) else "空（按 R 装填）")
		if InventoryManager.is_melee_item(String(slot.get("id", ""))):
			var modes: Array = InventoryManager.get_melee_modes(String(slot.get("id", "")))
			var mode_text := ""
			for m in modes:
				mode_text += ("/" if mode_text != "" else "") + ("刺" if String(m) == "thrust" else "劈砍")
			weapon_text += "\n攻击方式：%s%s" % [mode_text, "（X 切换）" if modes.size() > 1 else ""]
			if equip_slot_id == "weapon_secondary":
				weapon_text += "\n状态：手持（左键攻击）"
		if equip_slot_id == "weapon_main" and InventoryManager.is_bayonet_attached():
			weapon_text += "\n已装刺刀"
		tooltip_text = "%s\n%s / %s%s%s%s\n拖回背包装回；右键打开操作菜单" % [
			InventoryManager.get_display_name_for_slot(slot),
			String(data.get("category_name", "")),
			String(data.get("subcategory", "")),
			durability_text,
			defense_text,
			weapon_text,
		]
		mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	queue_redraw()

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if panel != null and panel.has_method("select_equipment_slot"):
				panel.call("select_equipment_slot", equip_slot_id)
		elif event.button_index == MOUSE_BUTTON_RIGHT:
			if not InventoryManager.get_equipment_slot(equip_slot_id).is_empty() \
					and panel != null and panel.has_method("show_equipment_context_menu"):
				panel.call("show_equipment_context_menu", equip_slot_id, event.global_position)
			accept_event()

func _get_drag_data(_at_position: Vector2):
	var slot: Dictionary = InventoryManager.get_equipment_slot(equip_slot_id)
	if slot.is_empty():
		return null
	var preview: Control = _make_drag_preview(slot)
	var drag_layer = get_tree().get_first_node_in_group("drag_preview_layer")
	if drag_layer != null and drag_layer.has_method("show_preview"):
		drag_layer.call("show_preview", preview)
	else:
		set_drag_preview(preview)
	return {
		"source": "equipment",
		"equip_slot_id": equip_slot_id,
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
	if source == "backpack" or source == "quickbar":
		return InventoryManager.can_equip(equip_slot_id, String(data.get("item_id", "")))
	return false

func _drop_data(_at_position: Vector2, data) -> void:
	if not (data is Dictionary):
		return
	var source: String = String(data.get("source", ""))
	var from_container := "quickbar" if source == "quickbar" else "backpack"
	var from_index: int = int(data.get("quickbar_index", data.get("slot_index", -1))) if source == "quickbar" else int(data.get("slot_index", -1))
	InventoryManager.equip_from_container(from_container, from_index, equip_slot_id)

func _draw() -> void:
	var rect := Rect2(Vector2.ZERO, size)
	var def := _slot_def()
	var slot: Dictionary = InventoryManager.get_equipment_slot(equip_slot_id)
	var font := get_theme_font("font")
	var border := Color(0.28, 0.25, 0.2, 0.9)
	if _hover:
		border = Color(0.62, 0.54, 0.4, 0.95)
	if active:
		border = Color(0.95, 0.76, 0.36, 1.0)
	if slot.is_empty():
		draw_rect(rect, Color(0.05, 0.045, 0.038, 0.92))
		if font != null:
			var label: String = String(def.get("label", ""))
			var font_size: int = max(8, int(size.x * 0.28))
			var text_size: Vector2 = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size)
			var pos := Vector2((size.x - text_size.x) * 0.5, (size.y + font.get_ascent(font_size) - font.get_descent(font_size)) * 0.5)
			draw_string(font, pos, label, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size, Color(0.45, 0.42, 0.36))
	else:
		var item_id: String = String(slot.get("id", ""))
		var data := ItemDB.get_item(item_id)
		var tint: Color = ItemDB.get_category_color(item_id)
		draw_rect(rect, Color(tint.r * 0.28 + 0.035, tint.g * 0.28 + 0.035, tint.b * 0.28 + 0.03, 0.97))
		draw_rect(Rect2(0.0, 0.0, size.x, 2.5), tint)
		var icon_tex: Texture2D = ItemDB.get_icon_texture(item_id)
		if icon_tex != null:
			var icon_size := 24.0
			draw_texture_rect(icon_tex, Rect2((size.x - icon_size) * 0.5, 2.0, icon_size, icon_size), false)
		elif font != null:
			var glyph: String = ItemDB.get_short_label(item_id)
			var glyph_size: int = max(11, int(size.x * 0.42))
			var glyph_text_size: Vector2 = font.get_string_size(glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size)
			var glyph_pos := Vector2(
				(size.x - glyph_text_size.x) * 0.5,
				(size.y + font.get_ascent(glyph_size) - font.get_descent(glyph_size)) * 0.5 - 1.0
			)
			draw_string(font, glyph_pos + Vector2(1.0, 1.0), glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size, Color(0.0, 0.0, 0.0, 0.75))
			draw_string(font, glyph_pos, glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size, Color(0.94, 0.89, 0.76))
		var durability_max: float = float(data.get("durability_max", 0.0))
		if durability_max > 0.0:
			var ratio: float = clampf(float(slot.get("durability", durability_max)) / maxf(1.0, durability_max), 0.0, 1.0)
			var bar_color := Color(0.45, 0.66, 0.32, 1.0)
			if ratio < 0.4:
				bar_color = Color(0.78, 0.28, 0.22, 1.0)
			elif ratio < 0.7:
				bar_color = Color(0.78, 0.62, 0.28, 1.0)
			draw_rect(Rect2(2.0, size.y - 4.0, size.x - 4.0, 2.5), Color(0.06, 0.05, 0.04, 0.9))
			draw_rect(Rect2(2.0, size.y - 4.0, (size.x - 4.0) * ratio, 2.5), bar_color)
	draw_rect(Rect2(0.5, 0.5, size.x - 1.0, size.y - 1.0), border, false, 1.0)
