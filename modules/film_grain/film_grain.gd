extends CanvasLayer

## 游戏世界内的胶片颗粒后处理层（在 world.tscn 中实例化，CanvasLayer 10）：
## 位于世界画面之上、HUD（20）与暂停菜单（30）之下；主菜单/设置等独立场景没有该节点。
## 显示状态由 SettingsManager.film_grain_enabled 决定，设置切换后同步。

@onready var overlay: ColorRect = $GrainOverlay

func _ready() -> void:
	SettingsManager.settings_changed.connect(_sync_with_settings)
	_sync_with_settings()

func _sync_with_settings() -> void:
	if overlay != null:
		overlay.visible = SettingsManager.film_grain_enabled
