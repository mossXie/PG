extends Control

## 背包浮窗：8×5 方格 + 右侧详情 + 左侧装备栏与方块人。
## 可拖动标题栏移动，不覆盖整个屏幕；空格不可点击选中，不显示“未选择物品”。

signal close_requested

const UI_THEME := preload("res://core/themes/menu_theme.tres")
const INVENTORY_CELL := preload("res://modules/inventory/inventory_cell.gd")
const EQUIPMENT_SLOT := preload("res://modules/inventory/equipment_slot.gd")
const EQUIPMENT_DUMMY := preload("res://modules/inventory/equipment_dummy.gd")
const WINDOW_SIZE := Vector2(820.0, 460.0)
const GRID_COLUMNS := 8
const GRID_CELLS := 40
const BODY_SLOT_SIZE := Vector2(34.0, 34.0)
const GEAR_SLOT_SIZE := Vector2(34.0, 34.0)
const WEAPON_SLOT_SIZE := Vector2(40.0, 40.0)

var _window: PanelContainer
var _header: HBoxContainer
var _grid: GridContainer
var _cells: Array = []
var _equipment_cells: Dictionary = {}
var _dummy: Control
var _defense_label: Label
var _weapon_label: Label
var _count_label: Label
var _weight_label: Label
var _weight_bar: ProgressBar
var _detail_name: Label
var _detail_meta: Label
var _detail_weight: Label
var _detail_state: Label
var _detail_effects: Label
var _detail_note: Label
var _use_button: Button
var _drop_button: Button
var _status_label: Label
var _context_layer: Control
var _context_panel: PanelContainer
var _context_buttons: VBoxContainer
var _context_source: Dictionary = {}
var _selected_index: int = -1
var _selected_item_id: String = ""
var _dragging_window: bool = false
var _drag_offset: Vector2 = Vector2.ZERO
var _placed: bool = false
var _center_pending: bool = false

func _ready() -> void:
	theme = UI_THEME
	add_to_group("inventory_panel")
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build()
	InventoryManager.inventory_changed.connect(_on_inventory_changed)
	visible = false
	refresh()

func _build() -> void:
	_window = PanelContainer.new()
	_window.name = "InventoryWindow"
	_window.custom_minimum_size = WINDOW_SIZE
	_window.size = WINDOW_SIZE
	_window.mouse_filter = Control.MOUSE_FILTER_STOP
	_window.add_theme_stylebox_override("panel", _panel_style(Color(0.075, 0.065, 0.055, 0.98), Color(0.36, 0.31, 0.24, 1.0), 10.0))
	add_child(_window)

	var root := VBoxContainer.new()
	root.add_theme_constant_override("separation", 5)
	_window.add_child(root)

	# 标题栏（拖拽区域）
	_header = HBoxContainer.new()
	_header.name = "Header"
	_header.mouse_filter = Control.MOUSE_FILTER_STOP
	_header.mouse_default_cursor_shape = Control.CURSOR_MOVE
	_header.add_theme_constant_override("separation", 8)
	_header.tooltip_text = "按住标题栏拖动窗口"
	_header.gui_input.connect(_on_header_gui_input)
	root.add_child(_header)
	var title := Label.new()
	title.text = "背包"
	title.mouse_filter = Control.MOUSE_FILTER_IGNORE
	title.add_theme_font_size_override("font_size", 20)
	title.add_theme_color_override("font_color", Color(0.92, 0.85, 0.7))
	_header.add_child(title)
	var drag_hint := Label.new()
	drag_hint.text = "按住标题栏拖动窗口；拖动方格可移动、交换、装备或放入下方快捷栏"
	drag_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	drag_hint.add_theme_font_size_override("font_size", 10)
	drag_hint.add_theme_color_override("font_color", Color(0.58, 0.54, 0.46))
	_header.add_child(drag_hint)
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_header.add_child(spacer)
	_count_label = Label.new()
	_count_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_count_label.add_theme_font_size_override("font_size", 10)
	_count_label.add_theme_color_override("font_color", Color(0.68, 0.64, 0.55))
	_header.add_child(_count_label)
	var close_button := Button.new()
	close_button.text = "×"
	close_button.tooltip_text = "关闭背包（Tab / Esc）"
	close_button.focus_mode = Control.FOCUS_NONE
	close_button.custom_minimum_size = Vector2(24.0, 22.0)
	close_button.add_theme_font_size_override("font_size", 14)
	close_button.pressed.connect(func() -> void: close_requested.emit())
	_header.add_child(close_button)

	_weight_label = Label.new()
	_weight_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_weight_label.add_theme_font_size_override("font_size", 12)
	_weight_label.add_theme_color_override("font_color", Color(0.86, 0.8, 0.66))
	root.add_child(_weight_label)

	_weight_bar = ProgressBar.new()
	_weight_bar.custom_minimum_size = Vector2(0.0, 6.0)
	_weight_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_weight_bar.show_percentage = false
	_weight_bar.max_value = 1.0
	_weight_bar.step = 0.001
	_style_progress_bar(_weight_bar, Color(0.68, 0.54, 0.3, 1.0))
	root.add_child(_weight_bar)

	var body := HBoxContainer.new()
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_theme_constant_override("separation", 8)
	root.add_child(body)

	# 左：装备栏 + 方块人
	var equipment_panel := PanelContainer.new()
	equipment_panel.custom_minimum_size = Vector2(225.0, 0.0)
	equipment_panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
	equipment_panel.add_theme_stylebox_override("panel", _panel_style(Color(0.06, 0.052, 0.044, 0.96), Color(0.25, 0.22, 0.17, 1.0), 8.0))
	body.add_child(equipment_panel)
	var equipment_box := VBoxContainer.new()
	equipment_box.add_theme_constant_override("separation", 4)
	equipment_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	equipment_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	equipment_panel.add_child(equipment_box)
	var equipment_title := Label.new()
	equipment_title.text = "装备"
	equipment_title.add_theme_font_size_override("font_size", 13)
	equipment_title.add_theme_color_override("font_color", Color(0.85, 0.72, 0.48))
	equipment_box.add_child(equipment_title)
	_defense_label = Label.new()
	_defense_label.text = "防御 0（减伤 0%）"
	_defense_label.tooltip_text = "已装备服饰/装具的防御合计：轻=1、中=2、重=3；每点减伤 4%，上限 40%。主动格挡另计。"
	_defense_label.add_theme_font_size_override("font_size", 9)
	_defense_label.add_theme_color_override("font_color", Color(0.62, 0.58, 0.5))
	equipment_box.add_child(_defense_label)
	_weapon_label = Label.new()
	_weapon_label.text = "武器（Q 切换）"
	_weapon_label.add_theme_font_size_override("font_size", 9)
	_weapon_label.add_theme_color_override("font_color", Color(0.62, 0.58, 0.5))
	equipment_box.add_child(_weapon_label)
	var weapon_row := HBoxContainer.new()
	weapon_row.name = "WeaponRow"
	weapon_row.add_theme_constant_override("separation", 6)
	equipment_box.add_child(weapon_row)
	for def in InventoryManager.EQUIPMENT_SLOT_DEFS:
		if String(def.get("group", "")) == "weapon":
			weapon_row.add_child(_make_equipment_cell(def, WEAPON_SLOT_SIZE))
	var body_area := Control.new()
	body_area.custom_minimum_size = Vector2(200.0, 140.0)
	body_area.mouse_filter = Control.MOUSE_FILTER_IGNORE
	equipment_box.add_child(body_area)
	_dummy = EQUIPMENT_DUMMY.new()
	_dummy.name = "EquipmentDummy"
	_dummy.position = Vector2(76.0, 4.0)
	_dummy.size = Vector2(48.0, 132.0)
	_dummy.mouse_filter = Control.MOUSE_FILTER_IGNORE
	body_area.add_child(_dummy)
	var body_positions := {
		"head": Vector2(4.0, 6.0),
		"inner": Vector2(40.0, 6.0),
		"body": Vector2(126.0, 6.0),
		"neck": Vector2(162.0, 6.0),
		"hands": Vector2(4.0, 80.0),
		"legs": Vector2(40.0, 80.0),
		"feet": Vector2(126.0, 80.0),
		"outer": Vector2(162.0, 80.0),
	}
	for def in InventoryManager.EQUIPMENT_SLOT_DEFS:
		if String(def.get("group", "")) != "body":
			continue
		var slot_id: String = String(def["id"])
		if not body_positions.has(slot_id):
			continue
		var cell = _make_equipment_cell(def, BODY_SLOT_SIZE)
		cell.position = body_positions[slot_id]
		body_area.add_child(cell)
	var gear_label := Label.new()
	gear_label.text = "肩/腰装具（肩带/腰带/弹药盒/背包/挂具等）"
	gear_label.add_theme_font_size_override("font_size", 9)
	gear_label.add_theme_color_override("font_color", Color(0.62, 0.58, 0.5))
	equipment_box.add_child(gear_label)
	var gear_grid := GridContainer.new()
	gear_grid.name = "GearGrid"
	gear_grid.columns = 4
	gear_grid.add_theme_constant_override("separation", 4)
	equipment_box.add_child(gear_grid)
	for def in InventoryManager.EQUIPMENT_SLOT_DEFS:
		if String(def.get("group", "")) == "gear":
			gear_grid.add_child(_make_equipment_cell(def, GEAR_SLOT_SIZE))

	# 中：背包方格
	var grid_panel := PanelContainer.new()
	grid_panel.custom_minimum_size = Vector2(353.0, 0.0)
	grid_panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
	grid_panel.add_theme_stylebox_override("panel", _panel_style(Color(0.055, 0.048, 0.04, 0.95), Color(0.25, 0.22, 0.17, 1.0), 6.0))
	body.add_child(grid_panel)
	_grid = GridContainer.new()
	_grid.columns = GRID_COLUMNS
	_grid.add_theme_constant_override("separation", 3)
	grid_panel.add_child(_grid)
	for i in range(GRID_CELLS):
		var cell = INVENTORY_CELL.new()
		cell.slot_index = i
		cell.panel = self
		_grid.add_child(cell)
		_cells.append(cell)

	# 右：物品详情
	var detail_panel := PanelContainer.new()
	detail_panel.custom_minimum_size = Vector2(200.0, 0.0)
	detail_panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	detail_panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
	detail_panel.add_theme_stylebox_override("panel", _panel_style(Color(0.08, 0.07, 0.058, 0.95), Color(0.25, 0.22, 0.17, 1.0), 8.0))
	body.add_child(detail_panel)
	var detail := VBoxContainer.new()
	detail.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	detail.size_flags_vertical = Control.SIZE_EXPAND_FILL
	detail.add_theme_constant_override("separation", 4)
	detail_panel.add_child(detail)

	_detail_name = Label.new()
	_detail_name.add_theme_font_size_override("font_size", 16)
	_detail_name.add_theme_color_override("font_color", Color(0.92, 0.85, 0.7))
	_detail_name.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	detail.add_child(_detail_name)
	_detail_meta = Label.new()
	_detail_meta.add_theme_font_size_override("font_size", 9)
	_detail_meta.add_theme_color_override("font_color", Color(0.62, 0.58, 0.5))
	_detail_meta.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	detail.add_child(_detail_meta)
	_detail_weight = Label.new()
	_detail_weight.add_theme_font_size_override("font_size", 11)
	_detail_weight.add_theme_color_override("font_color", Color(0.82, 0.77, 0.65))
	_detail_weight.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	detail.add_child(_detail_weight)
	_detail_state = Label.new()
	_detail_state.add_theme_font_size_override("font_size", 11)
	_detail_state.add_theme_color_override("font_color", Color(0.82, 0.77, 0.65))
	_detail_state.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	detail.add_child(_detail_state)
	_detail_effects = Label.new()
	_detail_effects.add_theme_font_size_override("font_size", 11)
	_detail_effects.add_theme_color_override("font_color", Color(0.76, 0.7, 0.54))
	_detail_effects.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	detail.add_child(_detail_effects)
	var note_header := Label.new()
	note_header.text = "考据 / 说明"
	note_header.add_theme_font_size_override("font_size", 10)
	note_header.add_theme_color_override("font_color", Color(0.62, 0.52, 0.36))
	detail.add_child(note_header)
	var note_scroll := ScrollContainer.new()
	note_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	note_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	detail.add_child(note_scroll)
	_detail_note = Label.new()
	_detail_note.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_detail_note.add_theme_font_size_override("font_size", 10)
	_detail_note.add_theme_color_override("font_color", Color(0.74, 0.7, 0.6))
	_detail_note.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	note_scroll.add_child(_detail_note)

	var actions := HBoxContainer.new()
	actions.add_theme_constant_override("separation", 6)
	detail.add_child(actions)
	_use_button = Button.new()
	_use_button.text = "使用"
	_use_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_style_small_button(_use_button)
	_use_button.pressed.connect(_on_use_pressed)
	actions.add_child(_use_button)
	_drop_button = Button.new()
	_drop_button.text = "丢弃 1 个"
	_drop_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_style_small_button(_drop_button)
	_drop_button.pressed.connect(_on_drop_pressed)
	actions.add_child(_drop_button)

	_status_label = Label.new()
	_status_label.text = ""
	_status_label.add_theme_font_size_override("font_size", 10)
	_status_label.add_theme_color_override("font_color", Color(0.85, 0.72, 0.48))
	_status_label.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	_status_label.custom_minimum_size = Vector2(0.0, 15.0)
	root.add_child(_status_label)
	var hint := Label.new()
	hint.text = "Tab / Esc 关闭　·　拖拽可移动/交换/装备/拖回快捷栏，数字键 1—5 使用快捷栏"
	hint.add_theme_font_size_override("font_size", 9)
	hint.add_theme_color_override("font_color", Color(0.55, 0.51, 0.44))
	root.add_child(hint)
	call_deferred("_enforce_window_size")

func _make_equipment_cell(def: Dictionary, cell_size: Vector2) -> Control:
	var cell = EQUIPMENT_SLOT.new()
	cell.equip_slot_id = String(def["id"])
	cell.panel = self
	cell.compact = cell_size.x < 30.0
	cell.custom_minimum_size = cell_size
	cell.size = cell_size
	_equipment_cells[String(def["id"])] = cell
	cell.call("refresh")
	return cell

func _panel_style(bg: Color, border: Color, margin: float) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = bg
	style.border_color = border
	style.set_border_width_all(2)
	style.set_corner_radius_all(0)
	style.content_margin_left = margin
	style.content_margin_right = margin
	style.content_margin_top = margin
	style.content_margin_bottom = margin
	return style

func _style_progress_bar(bar: ProgressBar, fill: Color) -> void:
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.15, 0.13, 0.1, 0.95)
	bg.set_corner_radius_all(0)
	var fg := StyleBoxFlat.new()
	fg.bg_color = fill
	fg.set_corner_radius_all(0)
	bar.add_theme_stylebox_override("background", bg)
	bar.add_theme_stylebox_override("fill", fg)

func _style_small_button(button: Button) -> void:
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_size_override("font_size", 12)
	button.custom_minimum_size = Vector2(0.0, 28.0)

# =====================================================================
# 窗口拖动与开关
# =====================================================================

func on_open() -> void:
	_status_label.text = ""
	if _context_layer != null:
		_context_layer.visible = false
	_window.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_window.size = WINDOW_SIZE
	call_deferred("_enforce_window_size")
	if not _placed:
		_placed = true
		_center_pending = true
	_clamp_window()
	if _selected_index < 0 or _selected_index >= InventoryManager.get_grid_size() \
			or InventoryManager.get_slot(_selected_index).is_empty():
		_selected_index = _first_filled_slot()
		_selected_item_id = String(InventoryManager.get_slot(_selected_index).get("id", "")) if _selected_index >= 0 else ""
	refresh()

func _enforce_window_size() -> void:
	if _window == null:
		return
	_window.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_window.size = WINDOW_SIZE
	if _center_pending:
		var view_size: Vector2 = get_viewport_rect().size
		_window.position = ((view_size - _window.size) * 0.5).max(Vector2.ZERO)
		_center_pending = false
	_clamp_window()

func _first_filled_slot() -> int:
	for i in range(InventoryManager.get_grid_size()):
		if not InventoryManager.get_slot(i).is_empty():
			return i
	return -1

func _on_header_gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_dragging_window = true
			_drag_offset = event.global_position - _window.position
		else:
			_dragging_window = false
	elif event is InputEventMouseMotion and _dragging_window:
		_window.position = event.global_position - _drag_offset
		_clamp_window()

func _clamp_window() -> void:
	var view_size: Vector2 = get_viewport_rect().size
	var max_pos := Vector2(
		maxf(0.0, view_size.x - _window.size.x),
		maxf(0.0, view_size.y - _window.size.y)
	)
	_window.position = Vector2(
		clampf(_window.position.x, 0.0, max_pos.x),
		clampf(_window.position.y, 0.0, max_pos.y)
	)

# =====================================================================
# 刷新与选择
# =====================================================================

func _on_inventory_changed() -> void:
	if _status_label != null:
		_status_label.text = ""
	if visible:
		refresh()

func refresh() -> void:
	if _weight_label == null:
		return
	var weight: float = InventoryManager.get_total_weight()
	var capacity: float = InventoryManager.get_capacity()
	var ratio: float = InventoryManager.get_weight_ratio()
	_count_label.text = "背包 %d/%d · 快捷栏 %d/%d · 装备 %d/%d 件 · 共 %d 件" % [
		InventoryManager.get_slot_count(), InventoryManager.get_grid_size(),
		InventoryManager.get_quickbar_count(), InventoryManager.QUICKBAR_SLOTS,
		InventoryManager.get_equipment_count(), InventoryManager.EQUIPMENT_SLOT_DEFS.size(),
		InventoryManager.get_total_item_count(),
	]
	_weight_label.text = "总负重 %.2f / %.2f kg（%d%%）%s" % [
		weight, capacity, int(round(ratio * 100.0)),
		"　超重" if ratio > 1.0 else "",
	]
	_weight_label.add_theme_color_override("font_color", Color(0.85, 0.38, 0.28) if ratio > 1.0 else Color(0.86, 0.8, 0.66))
	_weight_bar.value = clampf(ratio, 0.0, 1.0)
	var defense: int = InventoryManager.get_equipment_defense()
	_defense_label.text = "防御 %d（减伤 %d%%）" % [defense, int(round(minf(0.40, defense * 0.04) * 100.0))]
	_weapon_label.text = "武器（Q 切换）" + (" · 已装刺刀" if InventoryManager.is_bayonet_attached() else "")
	if _selected_index < 0 or _selected_index >= InventoryManager.get_grid_size() \
			or InventoryManager.get_slot(_selected_index).is_empty():
		_selected_index = _first_filled_slot()
		_selected_item_id = String(InventoryManager.get_slot(_selected_index).get("id", "")) if _selected_index >= 0 else ""
	for i in range(_cells.size()):
		var cell = _cells[i]
		cell.set_selected(i == _selected_index)
		cell.call("refresh")
	var active_weapon_slot: String = InventoryManager.get_active_weapon_slot()
	for slot_id in _equipment_cells.keys():
		var cell = _equipment_cells[slot_id]
		cell.set("active", String(slot_id) == active_weapon_slot)
		cell.call("refresh")
	_refresh_detail()

## 点击空格不改变当前选择，也不会出现“未选择物品”。
func select_slot(index: int) -> void:
	if index < 0 or index >= InventoryManager.get_grid_size():
		return
	var slot: Dictionary = InventoryManager.get_slot(index)
	if slot.is_empty():
		return
	_selected_index = index
	_selected_item_id = String(slot.get("id", ""))
	for i in range(_cells.size()):
		_cells[i].set_selected(i == _selected_index)
	_refresh_detail()

func select_equipment_slot(slot_id: String) -> void:
	var def: Dictionary = InventoryManager.find_equipment_def(slot_id)
	if def.is_empty():
		return
	var slot: Dictionary = InventoryManager.get_equipment_slot(slot_id)
	if slot.is_empty():
		_status_label.text = "装备栏：%s（空）" % String(def.get("name", slot_id))
	else:
		_status_label.text = "装备：%s（拖回背包可卸下）" % InventoryManager.get_display_name_for_slot(slot)

# =====================================================================
# 右键菜单（刺刀手持/装枪/卸下）
# =====================================================================

func _ensure_context_menu() -> void:
	if _context_layer != null:
		return
	_context_layer = Control.new()
	_context_layer.name = "ContextLayer"
	_context_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_context_layer.mouse_filter = Control.MOUSE_FILTER_STOP
	_context_layer.z_index = 100
	_context_layer.visible = false
	_context_layer.gui_input.connect(_on_context_backdrop_input)
	add_child(_context_layer)
	_context_panel = PanelContainer.new()
	_context_panel.name = "ContextMenu"
	_context_panel.mouse_filter = Control.MOUSE_FILTER_STOP
	_context_panel.add_theme_stylebox_override("panel", _panel_style(Color(0.085, 0.074, 0.06, 0.98), Color(0.65, 0.55, 0.38, 1.0), 6.0))
	_context_layer.add_child(_context_panel)
	_context_buttons = VBoxContainer.new()
	_context_buttons.add_theme_constant_override("separation", 2)
	_context_panel.add_child(_context_buttons)

func _hide_context_menu() -> void:
	if _context_layer != null:
		_context_layer.visible = false
	_context_source = {}

func _on_context_backdrop_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		_hide_context_menu()
		_context_layer.accept_event()

func _show_context_menu(actions: Array, source: Dictionary, at_position: Vector2) -> void:
	if actions.is_empty():
		_hide_context_menu()
		return
	_ensure_context_menu()
	for child in _context_buttons.get_children():
		_context_buttons.remove_child(child)
		child.queue_free()
	for action in actions:
		var button := Button.new()
		button.text = String(action.get("label", ""))
		button.focus_mode = Control.FOCUS_NONE
		button.custom_minimum_size = Vector2(0.0, 26.0)
		button.add_theme_font_size_override("font_size", 12)
		button.pressed.connect(_on_context_action.bind(String(action.get("id", ""))))
		_context_buttons.add_child(button)
	_context_source = source.duplicate(true)
	var menu_width := 176.0
	var menu_height: float = actions.size() * 28.0 + 12.0
	_context_panel.size = Vector2(menu_width, menu_height)
	var view_size: Vector2 = get_viewport_rect().size
	var pos := Vector2(
		clampf(at_position.x, 4.0, maxf(4.0, view_size.x - menu_width - 4.0)),
		clampf(at_position.y, 4.0, maxf(4.0, view_size.y - menu_height - 4.0))
	)
	_context_panel.position = pos
	_context_layer.visible = true

func show_item_context_menu(source_kind: String, index: int, at_position: Vector2) -> void:
	var slot: Dictionary = InventoryManager.get_slot(index) if source_kind == "backpack" else InventoryManager.get_quickbar_cell(index)
	if slot.is_empty():
		return
	var item_id := String(slot.get("id", ""))
	var actions: Array = []
	if InventoryManager.is_melee_item(item_id):
		actions.append({"id": "hold_melee", "label": "手持（近战）"})
		if InventoryManager.is_bayonet_item(item_id) and InventoryManager.main_weapon_supports_bayonet() \
				and not InventoryManager.is_bayonet_attached():
			actions.append({"id": "attach_bayonet", "label": "装到主武器上"})
	if actions.is_empty():
		return
	_show_context_menu(actions, {"type": source_kind, "index": index}, at_position)

func show_equipment_context_menu(slot_id: String, at_position: Vector2) -> void:
	var slot: Dictionary = InventoryManager.get_equipment_slot(slot_id)
	if slot.is_empty():
		return
	var item_id := String(slot.get("id", ""))
	var actions: Array = []
	if slot_id == "weapon_secondary" and InventoryManager.is_melee_item(item_id):
		if InventoryManager.is_bayonet_item(item_id) and InventoryManager.main_weapon_supports_bayonet() \
				and not InventoryManager.is_bayonet_attached():
			actions.append({"id": "attach_bayonet", "label": "装到主武器上"})
		actions.append({"id": "hold_melee", "label": "手持（近战）"})
		actions.append({"id": "return_secondary", "label": "收回背包"})
	elif slot_id == "weapon_main" and InventoryManager.is_firearm_item(item_id):
		if InventoryManager.is_bayonet_attached():
			actions.append({"id": "detach_bayonet", "label": "卸下刺刀"})
		elif InventoryManager.is_bayonet_item(InventoryManager.get_secondary_weapon_item_id()):
			actions.append({"id": "attach_bayonet", "label": "装上刺刀"})
	if actions.is_empty():
		return
	_show_context_menu(actions, {"type": "equipment", "slot": slot_id}, at_position)

func _on_context_action(action_id: String) -> void:
	var source_type := String(_context_source.get("type", ""))
	var source_index := int(_context_source.get("index", -1))
	_hide_context_menu()
	var message := ""
	match action_id:
		"hold_bayonet", "hold_melee":
			if source_type == "equipment":
				if InventoryManager.hold_equipped_melee():
					message = "已手持近战武器；Q 切换武器，左键攻击。"
			elif InventoryManager.hold_melee_from_container(source_type, source_index):
				message = "已手持近战武器；Q 切换武器，左键攻击。"
		"attach_bayonet":
			if source_type == "equipment":
				if InventoryManager.attach_equipped_bayonet():
					message = "刺刀已装到主武器上；按 F 可切换刺刀/射击模式。"
			elif InventoryManager.attach_bayonet_from_container(source_type, source_index):
				message = "刺刀已装到主武器上；按 F 可切换刺刀/射击模式。"
		"detach_bayonet":
			if InventoryManager.detach_bayonet():
				message = "已卸下刺刀：副武器槽为空时放入副武器槽，否则放入背包。"
		"return_bayonet", "return_secondary":
			if source_type == "equipment":
				if InventoryManager.return_secondary_to_backpack():
					message = "武器已收回背包。"
			else:
				message = "需要从副武器槽收回。"
		_:
			return
	if message == "":
		message = "无法执行该操作。"
	_status_label.text = message
	refresh()

func _refresh_detail() -> void:
	if _selected_index < 0 or _selected_index >= InventoryManager.get_grid_size():
		_detail_name.text = ""
		_detail_meta.text = ""
		_detail_weight.text = ""
		_detail_state.text = ""
		_detail_effects.text = ""
		_detail_note.text = ""
		_use_button.disabled = true
		_drop_button.disabled = true
		return
	var slot: Dictionary = InventoryManager.get_slot(_selected_index)
	if slot.is_empty():
		_detail_name.text = ""
		_detail_meta.text = ""
		_detail_weight.text = ""
		_detail_state.text = ""
		_detail_effects.text = ""
		_detail_note.text = ""
		_use_button.disabled = true
		_drop_button.disabled = true
		return
	var item_id: String = String(slot.get("id", ""))
	var data := ItemDB.get_item(item_id)
	_detail_name.text = InventoryManager.get_slot_display_name(_selected_index)
	_detail_meta.text = "编号 %s　%s / %s\n%s%s" % [
		item_id,
		String(data.get("category_name", "")),
		String(data.get("subcategory", "")),
		String(data.get("volume", "")),
		("　" + String(data.get("faction", ""))) if String(data.get("faction", "")) != "" else "",
	]
	var count: int = int(slot.get("count", 1))
	var total_weight: float = float(data.get("weight", 0.0)) * count
	var stack_text: String = ("可堆叠，上限 %d" % int(data.get("stack_limit", 1))) if bool(data.get("stackable", false)) else "不可堆叠"
	_detail_weight.text = "重量 %.2f kg / 件　数量 %d　合计 %.2f kg\n%s" % [
		float(data.get("weight", 0.0)), count, total_weight, stack_text,
	]
	var state_parts := PackedStringArray()
	var carry: String = String(data.get("carry", ""))
	if carry != "" and carry != "食用" and carry != "医疗":
		state_parts.append("携带级别：%s" % carry)
	if float(data.get("durability_max", 0.0)) > 0.0:
		state_parts.append("耐久：%d / %d" % [int(round(float(slot.get("durability", data.get("durability_max", 0.0))))), int(data.get("durability_max", 0.0))])
	var protection: String = String(data.get("stats", {}).get("protection", ""))
	if protection != "" and protection != "无" and protection != "—":
		state_parts.append("防御：%d（%s）" % [InventoryManager.get_item_defense(item_id), protection])
	if bool(data.get("perishable", false)) and float(data.get("shelf_life_hours", 0.0)) > 0.0:
		var hours: float = float(slot.get("freshness_seconds", 0.0)) / 3600.0
		state_parts.append("保鲜：已变质" if hours <= 0.0 else "保鲜剩余：%.1f 游戏小时" % hours)
	_detail_state.text = "\n".join(state_parts)
	var effect_text: String = InventoryManager.get_slot_effect_text(_selected_index)
	if bool(data.get("usable", false)):
		_detail_effects.text = "直接使用效果：" + (effect_text if effect_text != "" else "—")
		_use_button.disabled = false
		_use_button.tooltip_text = "进食、饮水、包扎或使用该物品"
	else:
		_detail_effects.text = "直接使用：尚未接入（依赖战斗 / 装填 / 制作 / 医疗等后续系统）"
		_use_button.disabled = true
		_use_button.tooltip_text = "该物品的用途将在对应系统接入后开放"
	_detail_note.text = String(data.get("note", ""))
	var original: String = String(data.get("original_name", ""))
	if original != "" and not String(data.get("note", "")).contains(original):
		_detail_note.text += "\n原文 / 历史原型：" + original
	_drop_button.disabled = false

func _on_use_pressed() -> void:
	if _selected_index < 0:
		return
	var message: String = InventoryManager.use_slot(_selected_index)
	_status_label.text = message
	refresh()

func _on_drop_pressed() -> void:
	if _selected_index < 0:
		return
	var slot: Dictionary = InventoryManager.get_slot(_selected_index)
	var item_name: String = ItemDB.get_item_name(String(slot.get("id", "")))
	if InventoryManager.drop_item(_selected_index, 1):
		_status_label.text = "已丢弃：%s ×1（落在附近地面）" % item_name
	refresh()

func handle_backpack_drop(target_index: int, data: Dictionary) -> void:
	var source: String = String(data.get("source", ""))
	var moved := false
	if source == "equipment":
		moved = InventoryManager.unequip_to_container(String(data.get("equip_slot_id", "")), "backpack", target_index)
	elif source == "quickbar":
		moved = InventoryManager.move_between_containers("quickbar", int(data.get("quickbar_index", data.get("slot_index", -1))), "backpack", target_index)
	else:
		var from_index: int = int(data.get("slot_index", -1))
		if from_index == target_index:
			return
		moved = InventoryManager.move_between_containers("backpack", from_index, "backpack", target_index)
	if moved:
		select_slot(target_index)
		_status_label.text = "已移动：%s" % InventoryManager.get_slot_display_name(target_index)
	else:
		_status_label.text = "无法放置到该格。"
	refresh()
