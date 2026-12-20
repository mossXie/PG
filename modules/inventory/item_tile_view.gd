extends Control

## 拖拽预览用物品小图块：与背包/快捷栏格使用同一套简易视觉标识。
## 无贴图时用分类色 + 名称末字 + 数量 + 耐久条；后续可替换为真实物品图标。

var slot_data: Dictionary = {}
var glyph_font_size: int = 20
var count_font_size: int = 10

func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	mouse_filter = Control.MOUSE_FILTER_IGNORE

func set_slot_data(slot: Dictionary) -> void:
	slot_data = slot.duplicate(true)
	queue_redraw()

func _draw() -> void:
	if slot_data.is_empty():
		return
	var item_id: String = String(slot_data.get("id", ""))
	var data := ItemDB.get_item(item_id)
	if data.is_empty():
		return
	var rect := Rect2(Vector2.ZERO, size)
	var tint: Color = ItemDB.get_category_color(item_id)
	draw_rect(rect, Color(tint.r * 0.28 + 0.035, tint.g * 0.28 + 0.035, tint.b * 0.28 + 0.03, 0.97))
	draw_rect(Rect2(0.0, 0.0, size.x, 3.0), tint)
	var font := get_theme_font("font")
	var icon_tex: Texture2D = ItemDB.get_icon_texture(item_id)
	if icon_tex != null:
		var icon_size := 30.0
		draw_texture_rect(icon_tex, Rect2((size.x - icon_size) * 0.5, 3.0, icon_size, icon_size), false)
	elif font != null:
		var glyph: String = ItemDB.get_short_label(item_id)
		var glyph_size: int = glyph_font_size
		var glyph_text_size: Vector2 = font.get_string_size(glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size)
		var glyph_pos := Vector2(
			(size.x - glyph_text_size.x) * 0.5,
			(size.y + font.get_ascent(glyph_size) - font.get_descent(glyph_size)) * 0.5 - 1.0
		)
		draw_string(font, glyph_pos + Vector2(1.0, 1.0), glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size, Color(0.0, 0.0, 0.0, 0.75))
		draw_string(font, glyph_pos, glyph, HORIZONTAL_ALIGNMENT_LEFT, -1.0, glyph_size, Color(0.94, 0.89, 0.76))
	var has_durability: bool = float(data.get("durability_max", 0.0)) > 0.0
	var count_text := ""
	if String(data.get("use_action", "")) == "drink_flask":
		count_text = "%d/%d" % [int(slot_data.get("portions", 0)), int(data.get("container_capacity", 3))]
	elif int(slot_data.get("count", 1)) > 1:
		count_text = str(int(slot_data.get("count", 1)))
	if count_text != "" and font != null:
		var count_text_size: Vector2 = font.get_string_size(count_text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, count_font_size)
		var count_pos := Vector2(size.x - count_text_size.x - 4.0, size.y - (7.0 if has_durability else 4.0))
		draw_string(font, count_pos + Vector2(1.0, 1.0), count_text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, count_font_size, Color(0.0, 0.0, 0.0, 0.9))
		draw_string(font, count_pos, count_text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, count_font_size, Color(0.95, 0.88, 0.68))
	if has_durability:
		var ratio: float = clampf(float(slot_data.get("durability", 100.0)) / maxf(1.0, float(data.get("durability_max", 100.0))), 0.0, 1.0)
		var bar_color := Color(0.45, 0.66, 0.32, 1.0)
		if ratio < 0.4:
			bar_color = Color(0.78, 0.28, 0.22, 1.0)
		elif ratio < 0.7:
			bar_color = Color(0.78, 0.62, 0.28, 1.0)
		draw_rect(Rect2(3.0, size.y - 4.5, size.x - 6.0, 3.0), Color(0.06, 0.05, 0.04, 0.9))
		draw_rect(Rect2(3.0, size.y - 4.5, (size.x - 6.0) * ratio, 3.0), bar_color)
	draw_rect(Rect2(0.5, 0.5, size.x - 1.0, size.y - 1.0), Color(0.65, 0.55, 0.38, 0.95), false, 1.0)
