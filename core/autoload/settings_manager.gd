extends Node

## 全局设置单例：负责显示设置与键位绑定。
## 配置持久化到 user://settings.cfg，启动时自动加载并应用。

const CONFIG_PATH := "user://settings.cfg"

const DEFAULT_WINDOW_MODE := DisplayServer.WINDOW_MODE_WINDOWED
const DEFAULT_VSYNC := DisplayServer.VSYNC_ENABLED
const DEFAULT_MAX_FPS := 0
const DEFAULT_RESOLUTION := Vector2i(1920, 1080)
const DEFAULT_FILM_GRAIN := true

# 可选标准分辨率
const STANDARD_RESOLUTIONS := [
	Vector2i(1280, 720),
	Vector2i(1366, 768),
	Vector2i(1600, 900),
	Vector2i(1920, 1080),
	Vector2i(2560, 1440),
	Vector2i(3840, 2160),
]

## 可重绑定的操作。default 内的描述符格式：
## {"type":"key","physical":键码} 或 {"type":"mouse","button":鼠标键}
const BIND_ACTIONS := [
	{
		"action": "move_up",
		"label": "移动：上",
		"default": [
			{ "type": "key", "physical": KEY_W },
			{ "type": "key", "physical": KEY_UP },
		],
	},
	{
		"action": "move_down",
		"label": "移动：下",
		"default": [
			{ "type": "key", "physical": KEY_S },
			{ "type": "key", "physical": KEY_DOWN },
		],
	},
	{
		"action": "move_left",
		"label": "移动：左",
		"default": [
			{ "type": "key", "physical": KEY_A },
			{ "type": "key", "physical": KEY_LEFT },
		],
	},
	{
		"action": "move_right",
		"label": "移动：右",
		"default": [
			{ "type": "key", "physical": KEY_D },
			{ "type": "key", "physical": KEY_RIGHT },
		],
	},
	{
		"action": "sprint",
		"label": "冲刺",
		"default": [ { "type": "key", "physical": KEY_SHIFT } ],
	},
	{
		"action": "crouch",
		"label": "潜行",
		"default": [ { "type": "key", "physical": KEY_CTRL } ],
	},
	{
		"action": "aim",
		"label": "瞄准",
		"default": [ { "type": "mouse", "button": MOUSE_BUTTON_RIGHT } ],
	},
	{
		"action": "open_character",
		"label": "角色面板",
		"default": [ { "type": "key", "physical": KEY_C } ],
	},
	{
		"action": "open_inventory",
		"label": "背包面板",
		"default": [ { "type": "key", "physical": KEY_TAB } ],
	},
	{
		"action": "open_help",
		"label": "帮助面板",
		"default": [
			{ "type": "key", "physical": KEY_H },
			{ "type": "key", "physical": KEY_F1 },
		],
	},
	{
		"action": "interact",
		"label": "交互 / 拾取",
		"default": [ { "type": "key", "physical": KEY_E } ],
	},
]

var window_mode: int = DEFAULT_WINDOW_MODE
var vsync_mode: int = DEFAULT_VSYNC
var max_fps: int = DEFAULT_MAX_FPS
var resolution: Vector2i = DEFAULT_RESOLUTION
var film_grain_enabled: bool = DEFAULT_FILM_GRAIN
## 键位：action -> Array<描述符>
var keybinds: Dictionary = {}

signal settings_changed

func _ready() -> void:
	_ensure_actions()
	_load_settings()
	apply_all()

# 返回当前屏幕可用的标准分辨率（不超过屏幕尺寸），并保证当前分辨率在列表中
func get_available_resolutions() -> Array:
	# 显示完整标准分辨率列表（含 2K/4K），不按当前屏幕过滤，以支持高分辨率显示器；
	# 窗口模式下选择超过屏幕的分辨率时，窗口可能超出屏幕。
	var result: Array = STANDARD_RESOLUTIONS.duplicate()
	if not result.has(resolution):
		result.append(resolution)
		result.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return a.x < b.x)
	return result

func apply_all() -> void:
	_apply_window_mode()
	_apply_resolution()
	_apply_vsync()
	Engine.max_fps = max_fps

func _apply_window_mode() -> void:
	DisplayServer.window_set_mode(window_mode)

func _apply_resolution() -> void:
	# Godot 4 不在运行时修改屏幕分辨率，全屏由系统处理；
	# 仅窗口模式下把保存的分辨率应用到窗口大小。
	if window_mode == DisplayServer.WINDOW_MODE_WINDOWED:
		DisplayServer.window_set_size(resolution)

func _apply_vsync() -> void:
	DisplayServer.window_set_vsync_mode(vsync_mode)

# ---- 由设置界面调用：修改后立即应用并保存 ----
func set_window_mode(value: int) -> void:
	window_mode = value
	_apply_window_mode()
	_apply_resolution()
	_commit()

func set_resolution(value: Vector2i) -> void:
	resolution = value
	_apply_resolution()
	_commit()

func set_vsync(value: int) -> void:
	vsync_mode = value
	_apply_vsync()
	_commit()

func set_max_fps(value: int) -> void:
	max_fps = value
	Engine.max_fps = max_fps
	_commit()

func set_film_grain(enabled: bool) -> void:
	film_grain_enabled = enabled
	_commit()

func reset_to_default() -> void:
	window_mode = DEFAULT_WINDOW_MODE
	vsync_mode = DEFAULT_VSYNC
	max_fps = DEFAULT_MAX_FPS
	resolution = DEFAULT_RESOLUTION
	film_grain_enabled = DEFAULT_FILM_GRAIN
	for entry in BIND_ACTIONS:
		var defaults: Array = entry["default"]
		keybinds[entry["action"]] = defaults.duplicate(true)
	apply_all()
	_apply_keybinds()
	_commit()

# =====================================================================
# 键位绑定
# =====================================================================

func _ensure_actions() -> void:
	for entry in BIND_ACTIONS:
		var action: String = entry["action"]
		if not InputMap.has_action(action):
			InputMap.add_action(action)
		if not keybinds.has(action):
			var defaults: Array = entry["default"]
			keybinds[action] = defaults.duplicate(true)

func get_action_label(action: String) -> String:
	for entry in BIND_ACTIONS:
		if String(entry["action"]) == action:
			return String(entry["label"])
	return action

## 返回可读的键位文本，例如 “W / ↑” 或 “鼠标右键”。
func get_bind_text(action: String) -> String:
	var binds: Array = keybinds.get(action, [])
	var parts := PackedStringArray()
	for desc in binds:
		if desc is Dictionary:
			parts.append(_desc_text(desc))
	if parts.is_empty():
		return "未绑定"
	return " / ".join(parts)

func _desc_text(desc: Dictionary) -> String:
	if String(desc.get("type", "")) == "mouse":
		return _mouse_text(int(desc.get("button", 0)))
	return _key_text(int(desc.get("physical", 0)))

func _key_text(key: int) -> String:
	match key:
		KEY_UP:
			return "↑"
		KEY_DOWN:
			return "↓"
		KEY_LEFT:
			return "←"
		KEY_RIGHT:
			return "→"
		KEY_SHIFT:
			return "Shift"
		KEY_CTRL:
			return "Ctrl"
		KEY_ALT:
			return "Alt"
		KEY_SPACE:
			return "空格"
		KEY_TAB:
			return "Tab"
		KEY_ENTER:
			return "回车"
		KEY_BACKSPACE:
			return "退格"
		KEY_ESCAPE:
			return "Esc"
	return OS.get_keycode_string(key)

func _mouse_text(button: int) -> String:
	match button:
		MOUSE_BUTTON_LEFT:
			return "鼠标左键"
		MOUSE_BUTTON_RIGHT:
			return "鼠标右键"
		MOUSE_BUTTON_MIDDLE:
			return "鼠标中键"
		MOUSE_BUTTON_WHEEL_UP:
			return "滚轮上"
		MOUSE_BUTTON_WHEEL_DOWN:
			return "滚轮下"
	return "鼠标键 %d" % button

## 设置新键位（替换该操作的全部按键事件）并立即生效、持久化。
func set_keybind(action: String, binds: Array) -> void:
	if not keybinds.has(action):
		return
	keybinds[action] = _sanitize_binds(binds)
	_apply_action(action)
	_commit()

func set_keybind_event(action: String, desc: Dictionary) -> void:
	set_keybind(action, [desc])

func reset_keybinds() -> void:
	for entry in BIND_ACTIONS:
		var defaults: Array = entry["default"]
		keybinds[entry["action"]] = defaults.duplicate(true)
	_apply_keybinds()
	_commit()

## 返回与 desc 冲突的其它操作标签；无冲突返回空字符串。
func find_conflict(action: String, desc: Dictionary) -> String:
	for entry in BIND_ACTIONS:
		if String(entry["action"]) == action:
			continue
		var binds: Array = keybinds.get(entry["action"], [])
		for other in binds:
			if other is Dictionary and _same_bind(other, desc):
				return String(entry["label"])
	return ""

func _same_bind(a: Dictionary, b: Dictionary) -> bool:
	if String(a.get("type", "")) != String(b.get("type", "")):
		return false
	if String(a.get("type", "")) == "mouse":
		return int(a.get("button", 0)) == int(b.get("button", 0))
	return int(a.get("physical", 0)) == int(b.get("physical", 0))

func _sanitize_binds(raw) -> Array:
	var result: Array = []
	if raw is Array:
		for item in raw:
			if item is Dictionary:
				var kind: String = String(item.get("type", ""))
				if kind == "key":
					var key: int = int(item.get("physical", 0))
					if key > 0:
						result.append({ "type": "key", "physical": key })
				elif kind == "mouse":
					var button: int = int(item.get("button", 0))
					if button > 0:
						result.append({ "type": "mouse", "button": button })
			if result.size() >= 4:
				break
	return result

func _apply_keybinds() -> void:
	for entry in BIND_ACTIONS:
		_apply_action(String(entry["action"]))

func _apply_action(action: String) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action)
	InputMap.action_erase_events(action)
	var binds: Array = keybinds.get(action, [])
	for desc in binds:
		if desc is Dictionary:
			var ev := _make_event(desc)
			if ev != null:
				InputMap.action_add_event(action, ev)

func _make_event(desc: Dictionary) -> InputEvent:
	var kind: String = String(desc.get("type", ""))
	if kind == "key":
		var ev := InputEventKey.new()
		ev.physical_keycode = int(desc.get("physical", 0))
		return ev
	if kind == "mouse":
		var mev := InputEventMouseButton.new()
		mev.button_index = int(desc.get("button", 0))
		return mev
	return null

func _commit() -> void:
	_save_settings()
	settings_changed.emit()

func _load_settings() -> void:
	keybinds.clear()
	for entry in BIND_ACTIONS:
		var defaults: Array = entry["default"]
		keybinds[entry["action"]] = defaults.duplicate(true)
	var cfg := ConfigFile.new()
	if cfg.load(CONFIG_PATH) != OK:
		_apply_keybinds()
		return
	window_mode = int(cfg.get_value("display", "window_mode", DEFAULT_WINDOW_MODE))
	vsync_mode = int(cfg.get_value("display", "vsync", DEFAULT_VSYNC))
	max_fps = int(cfg.get_value("general", "max_fps", DEFAULT_MAX_FPS))
	film_grain_enabled = bool(cfg.get_value("display", "film_grain", DEFAULT_FILM_GRAIN))
	var w: int = int(cfg.get_value("display", "resolution_w", DEFAULT_RESOLUTION.x))
	var h: int = int(cfg.get_value("display", "resolution_h", DEFAULT_RESOLUTION.y))
	resolution = Vector2i(w, h)
	if cfg.has_section("controls"):
		for entry in BIND_ACTIONS:
			var action: String = entry["action"]
			if cfg.has_section_key("controls", action):
				var loaded: Array = _sanitize_binds(cfg.get_value("controls", action, []))
				if not loaded.is_empty():
					keybinds[action] = loaded
	_apply_keybinds()

func _save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("display", "window_mode", window_mode)
	cfg.set_value("display", "vsync", vsync_mode)
	cfg.set_value("display", "resolution_w", resolution.x)
	cfg.set_value("display", "resolution_h", resolution.y)
	cfg.set_value("display", "film_grain", film_grain_enabled)
	cfg.set_value("general", "max_fps", max_fps)
	for entry in BIND_ACTIONS:
		var action: String = entry["action"]
		cfg.set_value("controls", action, keybinds.get(action, []))
	cfg.save(CONFIG_PATH)
