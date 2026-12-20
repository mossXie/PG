extends Node
## 存档管理单例：管理 10 个存档槽的创建、读取、删除、覆盖与元数据持久化。

signal slots_changed
## 自动存档写入完成后发出（HUD 用于显示“已自动存档”）
signal autosaved

const SLOT_COUNT := 10
const SAVE_DIR := "user://saves/"
const SAVE_PREFIX := "save_slot_"
const SAVE_EXT := ".cfg"
## 独立自动存档文件（不占用 10 个手动槽）
const AUTOSAVE_PATH := "user://autosave.cfg"

## 自动存档现实计时
var autosave_timer := 0.0

## 存档界面模式：LOAD 载入 / NEW 新游戏 / SAVE 游戏内保存
enum Mode { LOAD, NEW, SAVE }
var current_mode: Mode = Mode.LOAD
var selected_slot := -1
## 是否从游戏内暂停菜单进入子界面（决定返回时回游戏还是主菜单）
var in_game_context := false
## world 重新加载后是否自动打开暂停菜单（子界面返回暂停菜单时使用）
var reopen_pause_menu := false

func _ready() -> void:
	_ensure_save_dir()
	EventBus.sleep_state_changed.connect(_on_sleep_state_changed)

func _process(delta: float) -> void:
	# 周期性自动存档（暂停时本单例 _process 不执行，暂停不计入）
	autosave_timer += delta
	if autosave_timer >= GameConstants.AUTOSAVE_INTERVAL:
		autosave_timer = 0.0
		write_autosave()

func _ensure_save_dir() -> void:
	if not DirAccess.dir_exists_absolute(SAVE_DIR):
		DirAccess.make_dir_recursive_absolute(SAVE_DIR)

func _slot_path(slot: int) -> String:
	return SAVE_DIR + SAVE_PREFIX + str(slot) + SAVE_EXT

func slot_exists(slot: int) -> bool:
	return FileAccess.file_exists(_slot_path(slot))

## 返回全部槽的状态：[{ slot, exists, meta }]
func get_slot_infos() -> Array:
	var infos := []
	for i in SLOT_COUNT:
		var info := {"slot": i, "exists": slot_exists(i), "meta": {}}
		if info["exists"]:
			info["meta"] = load_meta(i)
		infos.append(info)
	return infos

func load_meta(slot: int) -> Dictionary:
	var cfg := ConfigFile.new()
	if cfg.load(_slot_path(slot)) != OK:
		return {}
	var meta := {}
	if cfg.has_section("meta"):
		for key in cfg.get_section_keys("meta"):
			meta[key] = cfg.get_value("meta", key)
	return meta

## 在指定槽创建新存档并写入初始元数据，返回是否成功
func create_save(slot: int) -> bool:
	_ensure_save_dir()
	TimeManager.reset_to_initial()
	BodyManager.reset_to_initial()
	InventoryManager.reset_to_initial()
	var cfg := ConfigFile.new()
	var time_now := Time.get_datetime_string_from_system(false, true)
	cfg.set_value("meta", "slot", slot)
	cfg.set_value("meta", "created_at", time_now)
	cfg.set_value("meta", "saved_at", time_now)
	cfg.set_value("meta", "ingame_day", 1)
	# 预留 data 分区：以后玩家、世界、物品等系统数据写入此处
	_write_game_data(cfg)
	var err := cfg.save(_slot_path(slot))
	if err == OK:
		slots_changed.emit()
	return err == OK

func delete_save(slot: int) -> bool:
	var err := DirAccess.remove_absolute(_slot_path(slot))
	if err == OK:
		slots_changed.emit()
	return err == OK

## 读取存档，当前返回元数据；以后扩展为完整游戏数据
func load_save(slot: int) -> Dictionary:
	var meta := load_meta(slot)
	var cfg := ConfigFile.new()
	if cfg.load(_slot_path(slot)) == OK:
		if cfg.has_section("data_time"):
			var time_data := {}
			for key in cfg.get_section_keys("data_time"):
				time_data[key] = cfg.get_value("data_time", key)
			TimeManager.from_dict(time_data)
		if cfg.has_section("data_body"):
			var body_data := {}
			for key in cfg.get_section_keys("data_body"):
				body_data[key] = cfg.get_value("data_body", key)
			BodyManager.from_dict(body_data)
		if cfg.has_section("data_inventory"):
			var inventory_data := {}
			for key in cfg.get_section_keys("data_inventory"):
				inventory_data[key] = cfg.get_value("data_inventory", key)
			InventoryManager.from_dict(inventory_data)
		else:
			# 旧存档没有背包数据：给出初始装备，避免空背包。
			InventoryManager.reset_to_initial()
	return meta

## 游戏内保存：把当前游戏写入指定槽（当前仅维护元数据，data 分区预留）
func save_game_to_slot(slot: int) -> bool:
	_ensure_save_dir()
	var time_now := Time.get_datetime_string_from_system(false, true)
	var created_at := time_now
	var ingame_day := 1
	# 目标槽已有存档：保留其创建时间与游戏天数，仅更新保存时间
	if slot_exists(slot):
		var old_meta := load_meta(slot)
		created_at = old_meta.get("created_at", time_now)
		ingame_day = old_meta.get("ingame_day", 1)
	# 新槽：尝试从当前所在槽继承游戏天数
	elif selected_slot >= 0 and slot_exists(selected_slot):
		ingame_day = load_meta(selected_slot).get("ingame_day", 1)

	var cfg := ConfigFile.new()
	cfg.set_value("meta", "slot", slot)
	cfg.set_value("meta", "created_at", created_at)
	cfg.set_value("meta", "saved_at", time_now)
	cfg.set_value("meta", "ingame_day", ingame_day)
	# 预留 data 分区：以后玩家、世界、物品等系统数据写入此处
	_write_game_data(cfg)
	var err := cfg.save(_slot_path(slot))
	if err == OK:
		slots_changed.emit()
	return err == OK

# ---- 自动存档 ----

## 写入独立自动存档：元数据 + 当前时间/疲劳数据
func write_autosave() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("meta", "saved_at", Time.get_datetime_string_from_system(false, true))
	cfg.set_value("meta", "is_autosave", true)
	_write_game_data(cfg)
	if cfg.save(AUTOSAVE_PATH) == OK:
		autosaved.emit()

## 写入当前时间与身体数据（手动存档与自动存档共用）
func _write_game_data(cfg: ConfigFile) -> void:
	var time_data := TimeManager.to_dict()
	for key in time_data.keys():
		cfg.set_value("data_time", key, time_data[key])
	var body_data := BodyManager.to_dict()
	for key in body_data.keys():
		cfg.set_value("data_body", key, body_data[key])
	var inventory_data := InventoryManager.to_dict()
	for key in inventory_data.keys():
		cfg.set_value("data_inventory", key, inventory_data[key])

## 睡眠唤醒时自动存档（入睡不存，醒来状态稳定再存）
func _on_sleep_state_changed(is_sleeping: bool) -> void:
	if not is_sleeping:
		autosave_timer = 0.0
		write_autosave()
