extends Control

const MAIN_MENU_SCENE := "res://modules/main_menu/main_menu.tscn"

@onready var info_label: Label = $CenterContainer/VBox/InfoLabel

func _ready() -> void:
	var slot := SaveManager.selected_slot
	if slot >= 0 and SaveManager.slot_exists(slot):
		var meta := SaveManager.load_meta(slot)
		info_label.text = "存档 %d — 第 %d 天\n游戏内容开发中" % [slot + 1, meta.get("ingame_day", 1)]

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		get_tree().change_scene_to_file(MAIN_MENU_SCENE)
