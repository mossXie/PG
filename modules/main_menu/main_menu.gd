extends Control

const SAVE_SELECT_SCENE := "res://modules/save_select/save_select.tscn"
const SETTINGS_SCENE := "res://modules/settings/settings.tscn"

@onready var load_button: Button = $MenuButtons/button_load_game
@onready var new_button: Button = $MenuButtons/button_new_game
@onready var quit_button: Button = $MenuButtons/button_quit
@onready var settings_button: Button = $MenuButtons/button_settings

func _ready() -> void:
	load_button.pressed.connect(_on_load_pressed)
	new_button.pressed.connect(_on_new_pressed)
	quit_button.pressed.connect(_on_quit_pressed)
	settings_button.pressed.connect(_on_settings_pressed)

func _on_load_pressed() -> void:
	SaveManager.current_mode = SaveManager.Mode.LOAD
	SaveManager.selected_slot = -1
	get_tree().change_scene_to_file(SAVE_SELECT_SCENE)

func _on_new_pressed() -> void:
	SaveManager.current_mode = SaveManager.Mode.NEW
	SaveManager.selected_slot = -1
	get_tree().change_scene_to_file(SAVE_SELECT_SCENE)

func _on_settings_pressed() -> void:
	get_tree().change_scene_to_file(SETTINGS_SCENE)

func _on_quit_pressed() -> void:
	get_tree().quit()
