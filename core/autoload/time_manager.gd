extends Node

## 时间管理全局单例：维护游戏时钟、时间倍率、疲劳累积与睡眠快进。
## 正常 24× 推进；睡眠 240× 快进，可按确认键/点击直接跳过等待。
## 暂停时（SceneTree.paused）本单例 _process 自动停止，时间天然冻结。

enum SleepState { AWAKE, SLEEPING }

## 手动时间流速（暂停/正常/快进/非常快进）
enum TimeSpeed { PAUSED, NORMAL, FAST, VERY_FAST }

const SPEED_SCALES := {
	TimeSpeed.NORMAL: GameConstants.TIME_SCALE_NORMAL,
	TimeSpeed.FAST: 60.0,
	TimeSpeed.VERY_FAST: 240.0,
}

## 新游戏初始时刻：第 1 天 06:00
const INITIAL_ELAPSED := 6.0 * 3600.0

var elapsed_seconds: float = INITIAL_ELAPSED
var sleep_state: int = SleepState.AWAKE
var time_speed: int = TimeSpeed.NORMAL

## 睡眠剩余游戏秒数
var sleep_remaining: float = 0.0

## 内部状态信号（跨系统事件走 EventBus）
signal time_changed
signal time_speed_changed(speed: int)
## 时间推进（供身体等系统结算）：game_seconds 为推进的游戏秒，sleeping 表示当前是否在睡眠
signal time_advanced(game_seconds: float, sleeping: bool)

func _process(delta: float) -> void:
	var scaled: float
	if sleep_state == SleepState.SLEEPING:
		# 睡眠中按确认键或点击，直接跳到醒来
		if Input.is_action_pressed("ui_accept") or Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
			_finish_sleep()
			return
		scaled = min(delta * GameConstants.TIME_SCALE_SLEEP, sleep_remaining)
		sleep_remaining -= scaled
	else:
		scaled = delta * get_current_scale()
	_advance(scaled)
	if sleep_state == SleepState.SLEEPING:
		if sleep_remaining <= 0.0:
			_finish_sleep()

## 设置手动时间流速；暂停切换 SceneTree.paused，其余恢复运行
func set_time_speed(speed: int) -> void:
	if speed == time_speed:
		return
	time_speed = speed
	get_tree().paused = (speed == TimeSpeed.PAUSED)
	time_speed_changed.emit(time_speed)

func get_current_scale() -> float:
	if time_speed == TimeSpeed.PAUSED:
		return 0.0
	return SPEED_SCALES[time_speed]

## 推进游戏时间，处理跨天与清醒疲劳
func _advance(game_seconds: float) -> void:
	var old_day := get_day()
	elapsed_seconds += game_seconds
	if get_day() != old_day:
		EventBus.day_changed.emit(get_day())
	time_advanced.emit(game_seconds, sleep_state == SleepState.SLEEPING)
	time_changed.emit()

# ---- 睡眠 ----

func start_sleep() -> void:
	if sleep_state == SleepState.SLEEPING:
		return
	sleep_state = SleepState.SLEEPING
	sleep_remaining = _seconds_until_wake()
	EventBus.sleep_state_changed.emit(true)

## 计算到下一个 WAKE_HOUR（清晨）的游戏秒数
func _seconds_until_wake() -> float:
	var day_seconds := fmod(elapsed_seconds, GameConstants.SECONDS_PER_GAME_DAY)
	var delta := GameConstants.WAKE_HOUR * 3600.0 - day_seconds
	if delta <= 0.0:
		delta += GameConstants.SECONDS_PER_GAME_DAY
	return delta

func _finish_sleep() -> void:
	# 按键跳过：把剩余时间一次性补完
	if sleep_remaining > 0.0:
		_advance(sleep_remaining)
		sleep_remaining = 0.0
	sleep_state = SleepState.AWAKE
	EventBus.sleep_state_changed.emit(false)

# ---- 时间读取 ----

func get_day() -> int:
	return int(floor(elapsed_seconds / GameConstants.SECONDS_PER_GAME_DAY)) + 1

func get_hour() -> int:
	return int(floor(fmod(elapsed_seconds, GameConstants.SECONDS_PER_GAME_DAY) / 3600.0))

func get_minute() -> int:
	return int(floor(fmod(elapsed_seconds, 3600.0) / 60.0))

## 24 小时制 HH:MM（供未来怀表/钟楼及调试显示使用）
func get_time_string() -> String:
	return "%02d:%02d" % [get_hour(), get_minute()]

func is_sleeping() -> bool:
	return sleep_state == SleepState.SLEEPING

# ---- 序列化（供存档系统调用）----

func to_dict() -> Dictionary:
	return {
		"elapsed_seconds": elapsed_seconds,
	}

func from_dict(data: Dictionary) -> void:
	elapsed_seconds = float(data.get("elapsed_seconds", INITIAL_ELAPSED))
	sleep_state = SleepState.AWAKE
	sleep_remaining = 0.0

func reset_to_initial() -> void:
	elapsed_seconds = INITIAL_ELAPSED
	sleep_state = SleepState.AWAKE
	sleep_remaining = 0.0
