extends Node

## 全局显示设置单例：负责加载、应用、保存显示相关设置。
## 配置持久化到 user://settings.cfg，启动时自动加载并应用。

const CONFIG_PATH := "user://settings.cfg"

const DEFAULT_WINDOW_MODE := DisplayServer.WINDOW_MODE_WINDOWED
const DEFAULT_VSYNC := DisplayServer.VSYNC_ENABLED
const DEFAULT_MAX_FPS := 0
const DEFAULT_RESOLUTION := Vector2i(1920, 1080)

# 可选标准分辨率
const STANDARD_RESOLUTIONS := [
	Vector2i(1280, 720),
	Vector2i(1366, 768),
	Vector2i(1600, 900),
	Vector2i(1920, 1080),
	Vector2i(2560, 1440),
	Vector2i(3840, 2160),
]

var window_mode: int = DEFAULT_WINDOW_MODE
var vsync_mode: int = DEFAULT_VSYNC
var max_fps: int = DEFAULT_MAX_FPS
var resolution: Vector2i = DEFAULT_RESOLUTION

signal settings_changed

func _ready() -> void:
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

func reset_to_default() -> void:
	window_mode = DEFAULT_WINDOW_MODE
	vsync_mode = DEFAULT_VSYNC
	max_fps = DEFAULT_MAX_FPS
	resolution = DEFAULT_RESOLUTION
	apply_all()
	_commit()

func _commit() -> void:
	_save_settings()
	settings_changed.emit()

func _load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(CONFIG_PATH) != OK:
		return
	window_mode = int(cfg.get_value("display", "window_mode", DEFAULT_WINDOW_MODE))
	vsync_mode = int(cfg.get_value("display", "vsync", DEFAULT_VSYNC))
	max_fps = int(cfg.get_value("general", "max_fps", DEFAULT_MAX_FPS))
	var w: int = int(cfg.get_value("display", "resolution_w", DEFAULT_RESOLUTION.x))
	var h: int = int(cfg.get_value("display", "resolution_h", DEFAULT_RESOLUTION.y))
	resolution = Vector2i(w, h)

func _save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("display", "window_mode", window_mode)
	cfg.set_value("display", "vsync", vsync_mode)
	cfg.set_value("display", "resolution_w", resolution.x)
	cfg.set_value("display", "resolution_h", resolution.y)
	cfg.set_value("general", "max_fps", max_fps)
	cfg.save(CONFIG_PATH)
