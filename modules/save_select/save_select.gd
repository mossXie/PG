extends Control

const MAIN_MENU_SCENE := "res://modules/main_menu/main_menu.tscn"
const WORLD_SCENE := "res://modules/world/world.tscn"

@onready var title_label: Label = $MainLayout/TitleLabel
@onready var slot_list: VBoxContainer = $MainLayout/ScrollContainer/SlotList
@onready var back_button: Button = $MainLayout/BottomButtons/BackButton
@onready var overwrite_dialog: ConfirmationDialog = $OverwriteDialog
@onready var delete_dialog: ConfirmationDialog = $DeleteDialog

var pending_slot := -1

func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	back_button.pressed.connect(_on_back)
	overwrite_dialog.confirmed.connect(_on_overwrite_confirmed)
	delete_dialog.confirmed.connect(_on_delete_confirmed)
	SaveManager.slots_changed.connect(_rebuild_slots)

	match SaveManager.current_mode:
		SaveManager.Mode.NEW:
			title_label.text = "开始新游戏"
		SaveManager.Mode.SAVE:
			title_label.text = "保存游戏"
		_:
			title_label.text = "载入游戏"

	_rebuild_slots()

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_on_back()

func _rebuild_slots() -> void:
	for child in slot_list.get_children():
		child.queue_free()
	for info in SaveManager.get_slot_infos():
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)

		var slot_btn := Button.new()
		slot_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		slot_btn.text = _slot_text(info)
		var slot_index: int = info["slot"]
		# 仅载入模式下空槽禁用；新游戏与保存模式空槽可用
		if SaveManager.current_mode == SaveManager.Mode.LOAD and not info["exists"]:
			slot_btn.disabled = true
		slot_btn.pressed.connect(_on_slot_pressed.bind(slot_index))
		row.add_child(slot_btn)

		var delete_btn := Button.new()
		delete_btn.text = "删除"
		delete_btn.visible = info["exists"]
		if info["exists"]:
			delete_btn.pressed.connect(_on_delete_pressed.bind(slot_index))
		row.add_child(delete_btn)

		slot_list.add_child(row)

func _slot_text(info: Dictionary) -> String:
	var n: int = info["slot"] + 1
	if not info["exists"]:
		return "存档 %d — 空" % n
	var day = info["meta"].get("ingame_day", 1)
	return "存档 %d — 第 %d 天" % [n, day]

func _on_slot_pressed(slot: int) -> void:
	SaveManager.selected_slot = slot
	match SaveManager.current_mode:
		SaveManager.Mode.LOAD:
			_load(slot)
		SaveManager.Mode.NEW:
			if SaveManager.slot_exists(slot):
				pending_slot = slot
				overwrite_dialog.popup_centered()
			else:
				_start_new(slot)
		SaveManager.Mode.SAVE:
			if SaveManager.slot_exists(slot):
				pending_slot = slot
				overwrite_dialog.popup_centered()
			else:
				_save_game(slot)

func _on_delete_pressed(slot: int) -> void:
	pending_slot = slot
	delete_dialog.popup_centered()

func _on_overwrite_confirmed() -> void:
	# 保存模式覆盖后执行写入，其余（新游戏）执行创建
	if SaveManager.current_mode == SaveManager.Mode.SAVE:
		_save_game(pending_slot)
	else:
		_start_new(pending_slot)

func _on_delete_confirmed() -> void:
	SaveManager.selected_slot = -1
	SaveManager.delete_save(pending_slot)

func _start_new(slot: int) -> void:
	SaveManager.create_save(slot)
	_enter_world()

func _save_game(slot: int) -> void:
	SaveManager.save_game_to_slot(slot)
	_enter_world()

func _load(slot: int) -> void:
	SaveManager.load_save(slot)
	_enter_world()

func _enter_world() -> void:
	# 保存模式完成后回到暂停菜单；载入/新游戏直接进入世界
	SaveManager.reopen_pause_menu = SaveManager.current_mode == SaveManager.Mode.SAVE
	SaveManager.in_game_context = false
	get_tree().change_scene_to_file(WORLD_SCENE)

func _on_back() -> void:
	var back_to_game := SaveManager.in_game_context
	SaveManager.in_game_context = false
	SaveManager.selected_slot = -1
	if back_to_game:
		# 从暂停菜单进入的子界面：返回暂停菜单
		SaveManager.reopen_pause_menu = true
		get_tree().change_scene_to_file(WORLD_SCENE)
	else:
		# 从主菜单进入：返回主菜单
		get_tree().change_scene_to_file(MAIN_MENU_SCENE)
