extends Node

## 主角身体机能系统（核心数据与模拟）
## 依据《主角身体机能数据规范》。物品/技能/环境/战斗/HUD 等后续系统通过公开方法对接。
## 时间源使用 TimeManager 的 time_advanced 信号，保留现有 240× 睡眠与手动变速规则。

signal stats_changed
signal died(reason: String)
signal stress_burst_started(forced: bool)
signal stress_burst_ended

enum SleepEnv { SHELTER, BARRACKS, FIELD_FIRE, FIELD_EXPOSED, RED_ZONE }
enum Activity { IDLE, WALK, SNEAK, RUN, HEAVY }

const SLEEP_RECOVERY_PER_HOUR := [30.0, 25.0, 20.0, 10.0, 10.0]

const SATIETY_BASE_PER_HOUR := 3.0
const HYDRATION_BASE_PER_HOUR := 6.0
const FATIGUE_BASE_PER_HOUR := 2.5
const FATIGUE_DEBT_PER_HOUR := 5.0
const FATIGUE_DEBT_THRESHOLD_HOURS := 18.0
const SLEEP_FULL_CLEAR_HOURS := 3.0
const SLEEP_NAP_MAX_RECOVERY := 15.0
const BLEED_CLOT_PER_MINUTE := 1.0
const PAIN_RECOVER_PER_HOUR := 2.0
const HP_REGEN_PER_HOUR := 1.0
const HP_REGEN_SLEEP_PER_HOUR := 3.0
const STRESS_LOAD_DECAY_CALM := 5.0
const STRESS_LOAD_DECAY_SLEEP := 10.0

# ---- 恐慌（新增；与 HUD/装填/瞄准联动）----
const PANIC_MAX := 100.0
const PANIC_SAFE_ENEMY_DISTANCE_M := 50.0
const PANIC_INTERRUPT_ENEMY_DISTANCE_M := 15.0
const PANIC_INTERRUPT_THRESHOLD := 70.0
const PANIC_DISCIPLINE_IMMUNE := 8.0
const PANIC_SAFE_DECAY_PER_SECOND := 2.0
const PANIC_STRESS_GAIN_PER_SECOND := 1.2
const PANIC_FATIGUE_GAIN_PER_SECOND := 0.4
const PANIC_ENEMY_PRESSURE_GAIN_PER_SECOND := 1.2
const PANIC_PRESSURE_MIN_DISTANCE_M := 10.0
const PANIC_DISCIPLINE_MIN_CAP_FACTOR := 0.10
const PANIC_PRESSURE_FALL_PER_SECOND := 4.0
const PANIC_DAMAGE_GAIN_MULT := 0.35
const PANIC_STRESS_BURST_RELIEF := 50.0
const RELOAD_FAILURE_BASE_CHANCE := 0.35
const RELOAD_FAILURE_CHANCE_PER_DISCIPLINE := 0.05
const AIM_FATIGUE_SPREAD_DEG := 0.8
const AIM_STRESS_SPREAD_DEG := 0.6
const AIM_PANIC_SPREAD_DEG := 1.0
const ARMOR_DEFENSE_REDUCTION_PER_POINT := 0.04
const ARMOR_DEFENSE_MAX_REDUCTION := 0.40

# ---- 连续属性 ----
var satiety: float = 100.0          # 饱腹度
var nutrition: float = 100.0        # 营养储备
var hydration: float = 100.0        # 水分
var fatigue: float = 0.0            # 疲劳
var awake_seconds: float = 0.0      # 连续清醒游戏秒
var hp: float = 100.0
var bleeding: float = 0.0
var pain: float = 0.0
var plague: float = 0.0             # 腐疫感染值
var stress_load: float = 0.0        # 应激负荷
var stress_burst_remaining: float = 0.0  # 应激爆发剩余游戏秒
var _panic_other: float = 0.0        # 非敌人压力造成的恐慌（受伤/疲劳/应激等）
var enemy_pressure_panic: float = 0.0  # 敌人距离压力贡献，受距离与纪律上限限制
var panic: float:
	get:
		return clampf(_panic_other + enemy_pressure_panic, 0.0, PANIC_MAX)
	set(value):
		# 直接赋值视为设定“非敌人压力”的恐慌，并清空敌人压力分量。
		_panic_other = clampf(value, 0.0, PANIC_MAX)
		enemy_pressure_panic = 0.0
var hours_since_meal: float = 0.0
var hours_since_drink: float = 0.0

# ---- 离散状态 ----
var injuries: Dictionary = { "leg": 0.0, "torso": 0.0, "head": 0.0 }  # 剩余游戏小时
var permanent_leg_amputation: bool = false
var diseases: Array = []             # [{ "type": String, "progress": float, "timer": float }]
var plague_infected: bool = false
var plague_active: bool = false
var plague_latent_remaining: float = 0.0
var plague_medicine_remaining: float = 0.0
var plague_bad_conditions: bool = false
var stress_burst_forced: bool = false
var stress_weakness_remaining: float = 0.0
var stress_immunity_penalty_remaining: float = 0.0
var forced_unconscious_remaining: float = 0.0
var is_dead: bool = false
var death_reason: String = ""
var bleeding_pressed: bool = false

# ---- 外部输入状态（后续系统设置）----
var sleep_environment: int = SleepEnv.FIELD_EXPOSED
var activity: int = Activity.IDLE
var carry_ratio: float = 1.0
var terrain_noise_multiplier: float = 1.0
var moving: bool = false
var environmental_cold: bool = false
var environmental_wet: bool = false
var environmental_swamp: bool = false
var environmental_heat: bool = false
var skills: Dictionary = {
	"discipline": 1.0,
	"survival": 1.0,
	"medical": 1.0,
	"plague_knowledge": 1.0,
	"load": 1.0,
}

# ---- 内部 ----
var _pending_segments: Array = []
var _tick_accum: float = 0.0
var _satiety_sum: float = 0.0
var _satiety_hours: float = 0.0
var _last_day: int = 1
var _sleeping_started: bool = false
var _sleep_elapsed_seconds: float = 0.0
var _fatigue_at_sleep_start: float = 0.0
var _microsleep_timer: float = 0.0
var _low_hp_stress_day: int = -1
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()

func _ready() -> void:
	TimeManager.time_advanced.connect(_on_time_advanced)
	EventBus.sleep_state_changed.connect(_on_sleep_state_changed)
	_rng.randomize()
	_last_day = TimeManager.get_day()

func _process(delta: float) -> void:
	if is_dead:
		return
	_update_panic(delta)
	_tick_accum += delta
	if _tick_accum >= GameConstants.STATE_TICK_INTERVAL:
		_tick_accum = fmod(_tick_accum, GameConstants.STATE_TICK_INTERVAL)
		_flush_pending()
		_after_tick()

# =====================================================================
# 时间输入与睡眠
# =====================================================================

func _on_time_advanced(game_seconds: float, sleeping: bool) -> void:
	if is_dead or game_seconds <= 0.0:
		return
	if sleeping:
		_sleep_elapsed_seconds += game_seconds
	if not _pending_segments.is_empty() \
			and bool(_pending_segments[-1].get("sleeping", false)) == sleeping:
		_pending_segments[-1]["seconds"] = float(_pending_segments[-1]["seconds"]) + game_seconds
	else:
		_pending_segments.append({ "seconds": game_seconds, "sleeping": sleeping })

func _on_sleep_state_changed(sleeping: bool) -> void:
	if sleeping:
		_flush_pending()
		_sleeping_started = true
		_sleep_elapsed_seconds = 0.0
		_fatigue_at_sleep_start = fatigue
		return
	_flush_pending()
	if _sleeping_started:
		var full_hours: float = _sleep_elapsed_seconds / 3600.0
		if full_hours >= SLEEP_FULL_CLEAR_HOURS:
			fatigue = 0.0
			awake_seconds = 0.0
			_microsleep_timer = 0.0
		elif full_hours < 1.0:
			fatigue = max(fatigue, _fatigue_at_sleep_start - SLEEP_NAP_MAX_RECOVERY)
		else:
			awake_seconds = 0.0
	_sleeping_started = false
	_sleep_elapsed_seconds = 0.0
	stats_changed.emit()

func _flush_pending() -> void:
	if _pending_segments.is_empty():
		return
	var segments := _pending_segments
	_pending_segments = []
	for seg in segments:
		if is_dead:
			break
		_integrate(float(seg["seconds"]), bool(seg["sleeping"]))
	stats_changed.emit()

func _integrate(seconds: float, sleeping: bool) -> void:
	var remaining := seconds
	var step_size: float = 12.0
	if sleeping and remaining > 3600.0:
		step_size = 60.0
	while remaining > 0.0001 and not is_dead:
		var step: float = min(remaining, step_size)
		_step(step, sleeping)
		remaining -= step

func _after_tick() -> void:
	if is_dead:
		return
	if TimeManager.get_day() != _last_day:
		_settle_nutrition_days()
	if fatigue >= 100.0 and not TimeManager.is_sleeping():
		TimeManager.start_sleep()

func _settle_nutrition_days() -> void:
	while _last_day < TimeManager.get_day():
		var avg := 0.0
		if _satiety_hours > 0.0001:
			avg = _satiety_sum / _satiety_hours
		if avg >= 50.0:
			nutrition = min(100.0, nutrition + 10.0)
		elif avg >= 30.0:
			pass
		elif avg >= 10.0:
			nutrition = max(0.0, nutrition - 15.0)
		else:
			nutrition = max(0.0, nutrition - 25.0)
		satiety = min(satiety, get_satiety_cap())
		_satiety_sum = 0.0
		_satiety_hours = 0.0
		_last_day += 1

func _step(seconds: float, sleeping: bool) -> void:
	var hours := seconds / 3600.0
	var minutes := seconds / 60.0
	_satiety_sum += satiety * hours
	_satiety_hours += hours
	hours_since_meal += hours
	hours_since_drink += hours

	# 离散计时器
	if stress_weakness_remaining > 0.0:
		stress_weakness_remaining = max(0.0, stress_weakness_remaining - seconds)
	if stress_immunity_penalty_remaining > 0.0:
		stress_immunity_penalty_remaining = max(0.0, stress_immunity_penalty_remaining - seconds)
	if forced_unconscious_remaining > 0.0:
		forced_unconscious_remaining = max(0.0, forced_unconscious_remaining - seconds)
	for part in injuries.keys():
		if float(injuries[part]) > 0.0:
			injuries[part] = max(0.0, float(injuries[part]) - hours)

	# ---- 代谢消耗 ----
	var sat_mult := 1.0
	var hyd_mult := 1.0
	match activity:
		Activity.SNEAK:
			sat_mult *= 1.1
			hyd_mult *= 1.1
		Activity.RUN, Activity.HEAVY:
			sat_mult *= 1.3
			hyd_mult *= 1.5
	if carry_ratio > 1.0:
		sat_mult *= 1.25
		hyd_mult *= 1.25
	if environmental_cold:
		sat_mult *= 1.25
	if environmental_swamp or environmental_heat:
		hyd_mult *= 1.2
	if _has_disease("dysentery"):
		sat_mult *= 1.5
		hyd_mult *= 1.5
	if sleeping:
		sat_mult *= 0.3
		hyd_mult *= 0.5
	satiety = max(0.0, satiety - SATIETY_BASE_PER_HOUR * sat_mult * hours)
	hydration = max(0.0, hydration - HYDRATION_BASE_PER_HOUR * hyd_mult * hours)

	# ---- 疲劳与清醒 ----
	if sleeping:
		var env_idx: int = clampi(sleep_environment, 0, SLEEP_RECOVERY_PER_HOUR.size() - 1)
		fatigue = max(0.0, fatigue - float(SLEEP_RECOVERY_PER_HOUR[env_idx]) * hours)
		stress_load = max(0.0, stress_load - STRESS_LOAD_DECAY_SLEEP * hours)
	else:
		awake_seconds += seconds
		var rate: float = FATIGUE_BASE_PER_HOUR
		if awake_seconds >= FATIGUE_DEBT_THRESHOLD_HOURS * 3600.0:
			rate = FATIGUE_DEBT_PER_HOUR
		var fmult := 1.0
		match activity:
			Activity.SNEAK:
				fmult += 0.10
			Activity.RUN:
				fmult += 0.30
			Activity.HEAVY:
				fmult += 0.20
		if _has_disease("cold"):
			fmult += 0.25
		if _has_disease("pneumonia"):
			fmult += 0.50
		fatigue = min(100.0, fatigue + rate * fmult * hours)
		if stress_burst_remaining <= 0.0 and satiety > 30.0 and hydration > 30.0:
			stress_load = max(0.0, stress_load - STRESS_LOAD_DECAY_CALM * hours)

	# ---- 应激爆发 ----
	if stress_burst_remaining > 0.0:
		stress_burst_remaining -= seconds
		if stress_burst_remaining <= 0.0:
			_end_stress_burst()

	# ---- 流血 / 疼痛 / 生命 ----
	if bleeding > 0.0:
		if not moving and bleeding <= 20.0:
			bleeding = max(0.0, bleeding - BLEED_CLOT_PER_MINUTE * minutes)
		var bleed_loss := 0.0
		if bleeding > 80.0 and not bleeding_pressed:
			bleed_loss = (bleeding / 10.0) * minutes
		elif bleeding > 50.0:
			bleed_loss = (bleeding / 20.0) * minutes
		if stress_burst_remaining > 0.0:
			bleed_loss *= 0.6
		hp -= bleed_loss

	if pain > 0.0 and hours_since_drink < 24.0:
		pain = max(0.0, pain - PAIN_RECOVER_PER_HOUR * hours)

	if bleeding <= 0.0 and satiety > 30.0 and hydration > 30.0:
		var heal: float = (HP_REGEN_SLEEP_PER_HOUR if sleeping else HP_REGEN_PER_HOUR) * hours
		if fatigue >= 70.0:
			heal *= 0.5
		if float(injuries["torso"]) > 0.0:
			heal *= 0.5
		hp = min(100.0, hp + heal)

	if _has_disease("pneumonia"):
		hp -= 1.0 * hours
	if _has_disease("dysentery"):
		hp -= 0.5 * hours
	if _has_disease("sepsis"):
		hp -= 2.0 * hours
	if _has_disease("wound_infection"):
		pain = min(100.0, pain + 10.0 * hours)

	if hours_since_meal > 168.0 and nutrition <= 0.0:
		hp -= 2.0 * hours
	if hours_since_drink > 72.0:
		hp -= 3.0 * hours

	# ---- 腐疫 ----
	if plague_latent_remaining > 0.0:
		plague_latent_remaining = max(0.0, plague_latent_remaining - seconds)
		if plague_latent_remaining <= 0.0:
			plague_active = true
	if plague_active:
		var p_rate: float = 6.0 if plague_bad_conditions else 4.0
		if plague_medicine_remaining > 0.0:
			plague_medicine_remaining = max(0.0, plague_medicine_remaining - seconds)
			p_rate = max(0.0, p_rate - 2.0)
		plague = min(100.0, plague + p_rate * hours)

	# ---- 普通疾病检定 ----
	_update_diseases(seconds, sleeping)

	# ---- 微睡眠 ----
	if not sleeping and stress_burst_remaining <= 0.0 and fatigue >= 90.0:
		_microsleep_timer += seconds
		if _microsleep_timer >= 3600.0:
			_microsleep_timer = 0.0
			var discipline: float = float(skills.get("discipline", 1.0))
			var chance: float = clamp(discipline * 0.08 + 0.30, 0.05, 0.95)
			if _rng.randf() > chance:
				forced_unconscious_remaining = _rng.randf_range(30.0, 120.0)
	elif not sleeping:
		_microsleep_timer = 0.0

	# ---- 上下限与死亡 ----
	hp = clamp(hp, 0.0, 100.0)
	bleeding = clamp(bleeding, 0.0, 100.0)
	pain = clamp(pain, 0.0, 100.0)
	satiety = clamp(satiety, 0.0, get_satiety_cap())
	nutrition = clamp(nutrition, 0.0, 100.0)
	hydration = clamp(hydration, 0.0, 100.0)
	fatigue = clamp(fatigue, 0.0, 100.0)
	plague = clamp(plague, 0.0, 100.0)
	stress_load = clamp(stress_load, 0.0, 100.0)
	_check_death()

func _update_diseases(seconds: float, sleeping: bool) -> void:
	var kept: Array = []
	for d in diseases:
		var item: Dictionary = d
		item["timer"] = float(item.get("timer", 0.0)) - seconds
		if float(item["timer"]) <= 0.0:
			item["timer"] = 6.0 * 3600.0
			var success: float = 0.5
			if satiety > 30.0:
				success += 0.10
			if hydration > 30.0:
				success += 0.10
			if fatigue < 50.0:
				success += 0.15
			if sleeping:
				success += 0.15
			if stress_immunity_penalty_remaining > 0.0:
				success -= 0.15
			success = clamp(success, 0.05, 0.95)
			if _rng.randf() <= success:
				item["progress"] = float(item.get("progress", 0.0)) - 20.0
			else:
				item["progress"] = min(100.0, float(item.get("progress", 0.0)) + 15.0)
		if float(item.get("progress", 0.0)) > 0.0:
			kept.append(item)
	diseases = kept

func _check_death() -> void:
	if is_dead:
		return
	if hp <= 0.0:
		_die("生命归零")
	elif plague >= 100.0:
		_die("腐疫转化")

func _die(reason: String) -> void:
	if is_dead:
		return
	is_dead = true
	death_reason = reason
	died.emit(reason)

func _end_stress_burst() -> void:
	stress_burst_remaining = 0.0
	var discipline: float = float(skills.get("discipline", 1.0))
	var add_fatigue: float = 25.0 if stress_burst_forced else 15.0
	fatigue = min(100.0, fatigue + add_fatigue * max(0.0, 1.0 - 0.03 * discipline))
	satiety = max(0.0, satiety - 5.0)
	stress_weakness_remaining = 600.0
	stress_immunity_penalty_remaining = 7200.0
	if bleeding > 0.0:
		bleeding = min(100.0, bleeding + 10.0)
	stress_burst_forced = false
	stress_burst_ended.emit()

# =====================================================================
# 外部输入接口（后续物品 / 战斗 / 环境 / 技能系统调用）
# =====================================================================

func eat(amount: float) -> void:
	if amount <= 0.0 or is_dead:
		return
	var mult := 1.0
	if hours_since_drink >= 24.0:
		mult = 0.5
	elif hours_since_drink >= 12.0:
		mult = 0.75
	var effective := amount * mult
	if nutrition < 30.0 and amount > 40.0:
		effective *= 0.5
		pain = min(100.0, pain + 10.0)
		fatigue = min(100.0, fatigue + 10.0)
	satiety = min(get_satiety_cap(), satiety + effective)
	hours_since_meal = 0.0
	stats_changed.emit()

func drink(amount: float) -> void:
	if amount <= 0.0 or is_dead:
		return
	var mult := 1.0
	if hours_since_meal >= 48.0:
		mult = 0.75
	hydration = min(100.0, hydration + amount * mult)
	hours_since_drink = 0.0
	stats_changed.emit()

func add_plague_dose(dose: float) -> void:
	if dose <= 0.0 or is_dead:
		return
	if not plague_infected:
		plague_infected = true
		plague_latent_remaining = _rng.randf_range(2.0, 12.0) * 3600.0
		plague_active = false
	plague = min(100.0, plague + dose)
	stats_changed.emit()

func add_injury(part: String, hours: float) -> void:
	if not injuries.has(part):
		return
	injuries[part] = max(float(injuries[part]), hours)
	stats_changed.emit()

func heal_injury(part: String) -> void:
	if injuries.has(part):
		injuries[part] = 0.0
		stats_changed.emit()

func apply_bandage(clean: bool = true) -> void:
	bleeding = max(0.0, bleeding - 30.0)
	if not clean and _rng.randf() < 0.5:
		add_disease("wound_infection")
	stats_changed.emit()

func add_disease(kind: String, progress: float = 10.0) -> void:
	for d in diseases:
		if String(d.get("type", "")) == kind:
			d["progress"] = float(d.get("progress", 0.0)) + progress
			return
	diseases.append({ "type": kind, "progress": progress, "timer": 6.0 * 3600.0 })
	stats_changed.emit()

func cure_disease(kind: String) -> void:
	var kept: Array = []
	for d in diseases:
		if String(d.get("type", "")) != kind:
			kept.append(d)
	diseases = kept
	stats_changed.emit()

func use_plague_medicine() -> void:
	plague_medicine_remaining = 6.0 * 3600.0

func medical_check(skill_level: int = -1, extra: float = 0.0) -> bool:
	var skill: float = float(skill_level) if skill_level >= 0 else float(skills.get("medical", 1.0))
	var chance: float = clamp(skill * 0.08 + 0.50 + extra, 0.05, 0.95)
	return _rng.randf() <= chance

func apply_damage(amount: float, damage_type: String = "generic") -> void:
	if amount <= 0.0 or is_dead:
		return
	# 已装备服饰/装具的“防御”点数现在接入通用减伤：每点 4%，上限 40%。
	# 饥饿/疲劳等消耗型“伤害”不受护甲影响。
	if damage_type != "exhaustion":
		var inventory := get_node_or_null("/root/InventoryManager")
		if inventory != null and inventory.has_method("get_equipment_defense"):
			var defense: float = float(inventory.call("get_equipment_defense"))
			var reduction: float = clampf(defense * ARMOR_DEFENSE_REDUCTION_PER_POINT, 0.0, ARMOR_DEFENSE_MAX_REDUCTION)
			amount *= 1.0 - reduction
	hp = max(0.0, hp - amount)
	var pain_gain := amount * 0.6
	var bleed_gain := 0.0
	match damage_type:
		"bullet":
			pain_gain = amount * 0.8
			bleed_gain = amount * 0.5
		"blade":
			pain_gain = amount * 0.7
			bleed_gain = amount * 0.4
		"bite":
			pain_gain = amount * 0.7
			bleed_gain = amount * 0.3
			add_plague_dose(_rng.randf_range(15.0, 25.0))
		"crush":
			pain_gain = amount
			bleed_gain = amount * 0.2
			add_injury("leg", 24.0)
		"exhaustion":
			pain_gain = amount * 0.3
	pain = min(100.0, pain + pain_gain)
	bleeding = min(100.0, bleeding + bleed_gain)
	add_panic(amount * PANIC_DAMAGE_GAIN_MULT)
	if amount >= 15.0:
		trigger_stress_burst(false)
	if hp <= 15.0:
		var day := TimeManager.get_day()
		if _low_hp_stress_day != day:
			_low_hp_stress_day = day
			trigger_stress_burst(false)
	_check_death()
	stats_changed.emit()

func trigger_stress_burst(forced: bool = false) -> bool:
	if is_dead or stress_load >= 85.0:
		return false
	if forced:
		if stress_load >= 70.0:
			return false
		if pain < 30.0 and fatigue < 70.0:
			return false
	var discipline: float = float(skills.get("discipline", 1.0))
	var duration: float = 180.0 * 60.0 * (1.0 + 0.03 * discipline)
	var load_gain: float = 25.0
	if forced:
		duration *= 0.5
		load_gain = 35.0
	if stress_load >= 60.0:
		duration *= 0.5
	elif stress_load >= 30.0:
		duration *= 0.75
	load_gain *= max(0.0, 1.0 - 0.02 * discipline)
	stress_load = min(100.0, stress_load + load_gain)
	stress_burst_remaining = duration
	stress_burst_forced = forced
	# 应激爆发会显著降低恐慌（爆发本身仍可能由疼痛/伤害概率性触发）。
	_apply_panic_relief(PANIC_STRESS_BURST_RELIEF)
	stress_burst_started.emit(forced)
	stats_changed.emit()
	return true

func set_activity(value: int) -> void:
	activity = value

func set_carry_ratio(value: float) -> void:
	carry_ratio = max(0.0, value)

func set_terrain_noise_multiplier(value: float) -> void:
	terrain_noise_multiplier = clamp(value, 0.0, 3.0)

func set_moving(value: bool) -> void:
	moving = value

func set_sleep_environment(value: int) -> void:
	sleep_environment = clampi(value, 0, SLEEP_RECOVERY_PER_HOUR.size() - 1)

func set_skill(name: String, level: float) -> void:
	skills[name] = clampi(level, 1.0, 10.0)

func set_environmental(flag: String, value: bool) -> void:
	match flag:
		"cold": environmental_cold = value
		"wet": environmental_wet = value
		"swamp": environmental_swamp = value
		"heat": environmental_heat = value

# =====================================================================
# 阶段与效果读取
# =====================================================================

func get_satiety_cap() -> float:
	return 40.0 + nutrition * 0.6

func get_hunger_stage() -> int:
	if hours_since_meal < 24.0:
		return 0
	if hours_since_meal < 48.0:
		return 1
	if hours_since_meal < 72.0:
		return 2
	if hours_since_meal < 120.0:
		return 3
	if hours_since_meal < 168.0:
		return 4
	return 5

func get_thirst_stage() -> int:
	if hours_since_drink < 12.0:
		return 0
	if hours_since_drink < 24.0:
		return 1
	if hours_since_drink < 48.0:
		return 2
	if hours_since_drink < 72.0:
		return 3
	return 4

func get_fatigue_stage() -> int:
	if fatigue >= 100.0:
		return 4
	if fatigue >= 90.0:
		return 3
	if fatigue >= 70.0:
		return 2
	if fatigue >= 50.0:
		return 1
	return 0

func get_pain_stage() -> int:
	if pain >= 90.0:
		return 3
	if pain >= 70.0:
		return 2
	if pain >= 30.0:
		return 1
	return 0

func get_bleeding_stage() -> int:
	if bleeding > 80.0:
		return 4
	if bleeding > 50.0:
		return 3
	if bleeding > 20.0:
		return 2
	if bleeding > 0.0:
		return 1
	return 0

func get_plague_stage() -> int:
	if plague >= 100.0:
		return 5
	if plague >= 90.0:
		return 4
	if plague >= 70.0:
		return 3
	if plague >= 40.0:
		return 2
	if plague >= 10.0:
		return 1
	return 0

func get_stress_stage() -> int:
	if stress_load >= 85.0:
		return 3
	if stress_load >= 60.0:
		return 2
	if stress_load >= 30.0:
		return 1
	return 0

func is_stress_burst_active() -> bool:
	return stress_burst_remaining > 0.0

# =====================================================================
# 恐慌（换弹/瞄准共享；纪代替“心理”属性）
# =====================================================================

func _discipline_level() -> float:
	return float(skills.get("discipline", 1.0))

func _panic_resistance() -> float:
	# 纪律越高，恐慌增长越慢；1 级为 1.0，10 级约 0.55。
	return clampf(1.10 - 0.05 * (_discipline_level() - 1.0), 0.40, 1.0)

## 敌人距离压力能造成的恐慌上限：50m→0，10m→100，10m 内为 100。
## 再乘纪律上限系数（1 级 1.0，10 级 0.10；满级 10m 内也只能到约 10 恐慌）。
func get_enemy_panic_cap(distance_m: float = -1.0) -> float:
	var dist: float = distance_m if distance_m >= 0.0 else _compute_nearest_enemy_distance_m()
	var base_cap: float = clampf(
		(PANIC_SAFE_ENEMY_DISTANCE_M - dist) / (PANIC_SAFE_ENEMY_DISTANCE_M - PANIC_PRESSURE_MIN_DISTANCE_M),
		0.0, 1.0) * PANIC_MAX
	var level_t: float = clampf((_discipline_level() - 1.0) / 9.0, 0.0, 1.0)
	var cap_factor: float = lerpf(1.0, PANIC_DISCIPLINE_MIN_CAP_FACTOR, level_t)
	return base_cap * cap_factor

func _compute_nearest_enemy_distance_m() -> float:
	var player := get_tree().get_first_node_in_group("player") as Node2D
	if player == null:
		return INF
	var nearest: float = INF
	for node in get_tree().get_nodes_in_group("enemy"):
		if not (node is Node2D) or not is_instance_valid(node):
			continue
		if node is CanvasItem and not node.is_visible_in_tree():
			continue
		var dist: float = player.global_position.distance_to(node.global_position)
		nearest = minf(nearest, dist / GameConstants.PIXELS_PER_VISUAL_METER)
	return nearest

func get_nearest_enemy_distance_m() -> float:
	return _compute_nearest_enemy_distance_m()

func _update_panic(delta: float) -> void:
	var enemy_dist: float = _compute_nearest_enemy_distance_m()
	var resistance: float = _panic_resistance()
	var other_gain: float = (
		stress_load / 100.0 * PANIC_STRESS_GAIN_PER_SECOND
		+ fatigue / 100.0 * PANIC_FATIGUE_GAIN_PER_SECOND
	) * resistance
	if enemy_dist > PANIC_SAFE_ENEMY_DISTANCE_M:
		# 安全环境（离敌对单位 50m 以上）：恐慌恢复。
		_panic_other = clampf(_panic_other + (other_gain - PANIC_SAFE_DECAY_PER_SECOND) * delta, 0.0, PANIC_MAX)
		# 敌人压力分量缓慢归零；不重复扣减非敌人压力部分。
		enemy_pressure_panic = move_toward(enemy_pressure_panic, 0.0, PANIC_PRESSURE_FALL_PER_SECOND * delta)
	else:
		# 敌对单位逼近：非敌人压力部分照常累加；敌人压力部分按距离/纪律上限缓慢上升或回落。
		_panic_other = clampf(_panic_other + other_gain * delta, 0.0, PANIC_MAX)
		var pressure: float = 1.0 - clampf(enemy_dist / PANIC_SAFE_ENEMY_DISTANCE_M, 0.0, 1.0)
		var cap: float = get_enemy_panic_cap(enemy_dist)
		if enemy_pressure_panic < cap:
			var pressure_gain: float = pressure * PANIC_ENEMY_PRESSURE_GAIN_PER_SECOND * resistance
			enemy_pressure_panic = minf(cap, enemy_pressure_panic + pressure_gain * delta)
		elif enemy_pressure_panic > cap:
			# 敌人拉远或纪律提高后，慢慢回落到新的距离上限。
			enemy_pressure_panic = move_toward(enemy_pressure_panic, cap, PANIC_PRESSURE_FALL_PER_SECOND * delta)

func add_panic(amount: float) -> void:
	if amount == 0.0:
		return
	if amount > 0.0:
		amount *= _panic_resistance()
	_panic_other = clampf(_panic_other + amount, 0.0, PANIC_MAX)

func _apply_panic_relief(amount: float) -> void:
	if amount <= 0.0:
		return
	var target: float = maxf(0.0, panic - amount)
	# 分量总和可能因 100 上限而高于显示值；按显示目标压减，优先削减敌人压力。
	var reduction: float = maxf(0.0, (_panic_other + enemy_pressure_panic) - target)
	var enemy_cut: float = minf(enemy_pressure_panic, reduction)
	enemy_pressure_panic -= enemy_cut
	reduction -= enemy_cut
	_panic_other = maxf(0.0, _panic_other - reduction)

func get_panic_stage() -> int:
	if panic >= 90.0:
		return 3
	if panic >= 70.0:
		return 2
	if panic >= 40.0:
		return 1
	return 0

## 装填条件倍率：疲劳、应激负荷、恐慌越高越慢。
func get_reload_condition_multiplier() -> float:
	return 1.0 + 0.30 * fatigue / 100.0 + 0.20 * stress_load / 100.0 + 0.15 * panic / 100.0

## 应激爆发时每次装填的失败风险（额外 +1—3 秒），随纪律等级降低到 0。
func get_reload_failure_chance() -> float:
	return maxf(0.0, RELOAD_FAILURE_BASE_CHANCE - RELOAD_FAILURE_CHANCE_PER_DISCIPLINE * (_discipline_level() - 1.0))

## 恐慌达到阈值、敌方在 15m 内且纪律等级未到免疫线时，强制中断装填。
func should_panic_interrupt_reload() -> bool:
	if _discipline_level() >= PANIC_DISCIPLINE_IMMUNE:
		return false
	if panic < PANIC_INTERRUPT_THRESHOLD:
		return false
	return _compute_nearest_enemy_distance_m() <= PANIC_INTERRUPT_ENEMY_DISTANCE_M

## 疲劳、应激、恐慌对瞄准散布的额外角度（度）。
func get_aim_spread_penalty_deg() -> float:
	return (
		AIM_FATIGUE_SPREAD_DEG * fatigue / 100.0
		+ AIM_STRESS_SPREAD_DEG * stress_load / 100.0
		+ AIM_PANIC_SPREAD_DEG * panic / 100.0
	)

func is_unconscious() -> bool:
	return forced_unconscious_remaining > 0.0

func has_leg_injury() -> bool:
	return permanent_leg_amputation or float(injuries.get("leg", 0.0)) > 0.0

func is_overloaded() -> bool:
	return carry_ratio > 1.0

func get_movement_multiplier() -> float:
	var m := 1.0
	if not is_stress_burst_active():
		if fatigue >= 70.0:
			m *= 0.85
		if pain >= 30.0:
			m *= 0.90
	if has_leg_injury():
		m *= 0.70
	var hs := get_hunger_stage()
	if hs == 2:
		m *= 0.90
	elif hs == 4:
		m *= 0.80
	var ts := get_thirst_stage()
	if ts == 2:
		m *= 0.90
	if _has_disease("pneumonia"):
		m *= 0.80
	if plague >= 70.0:
		m *= 0.70
	if is_stress_burst_active():
		m *= 1.20
	return max(0.20, m)

func get_loading_multiplier() -> float:
	var m := 1.0
	if not is_stress_burst_active():
		if fatigue >= 70.0:
			m *= 0.80
		elif fatigue >= 50.0:
			m *= 0.90
		if pain >= 30.0:
			m *= 0.85
	var hs := get_hunger_stage()
	if hs == 1:
		m *= 0.90
	var ts := get_thirst_stage()
	if ts == 1:
		m *= 0.90
	elif ts >= 2:
		m *= 0.80
	if stress_weakness_remaining > 0.0:
		m *= 0.80
	return m

func get_aim_multiplier() -> float:
	var m := 1.0
	if not is_stress_burst_active() and pain >= 70.0:
		m *= 0.70
	if stress_weakness_remaining > 0.0:
		m *= 0.85
	return m

func get_melee_multiplier() -> float:
	var m := 1.0
	if get_hunger_stage() == 2:
		m *= 0.85
	if not is_stress_burst_active() and pain >= 70.0:
		m *= 0.80
	if is_stress_burst_active():
		m *= 1.15
	return m

func get_vision_multiplier() -> float:
	var m := 1.0
	if float(injuries.get("head", 0.0)) > 0.0:
		m *= 0.70
	if get_thirst_stage() == 3:
		m *= 0.70
	return m

func get_carry_capacity() -> float:
	return 10.0 + float(skills.get("load", 1.0)) * 5.0

func get_carry_capacity_multiplier() -> float:
	var m := 1.0
	if get_hunger_stage() == 3:
		m *= 0.80
	if float(injuries.get("torso", 0.0)) > 0.0:
		m *= 0.70
	if permanent_leg_amputation:
		m *= 0.80
	return m

func _has_disease(kind: String) -> bool:
	for d in diseases:
		if String(d.get("type", "")) == kind:
			return true
	return false

# =====================================================================
# 存读档
# =====================================================================

func to_dict() -> Dictionary:
	return {
		"satiety": satiety,
		"nutrition": nutrition,
		"hydration": hydration,
		"fatigue": fatigue,
		"awake_seconds": awake_seconds,
		"hp": hp,
		"bleeding": bleeding,
		"pain": pain,
		"plague": plague,
		"stress_load": stress_load,
		"panic": panic,
		"panic_other": _panic_other,
		"enemy_pressure_panic": enemy_pressure_panic,
		"stress_burst_remaining": stress_burst_remaining,
		"hours_since_meal": hours_since_meal,
		"hours_since_drink": hours_since_drink,
		"injuries": injuries.duplicate(true),
		"permanent_leg_amputation": permanent_leg_amputation,
		"diseases": diseases.duplicate(true),
		"plague_infected": plague_infected,
		"plague_active": plague_active,
		"plague_latent_remaining": plague_latent_remaining,
		"plague_medicine_remaining": plague_medicine_remaining,
		"plague_bad_conditions": plague_bad_conditions,
		"stress_burst_forced": stress_burst_forced,
		"stress_weakness_remaining": stress_weakness_remaining,
		"stress_immunity_penalty_remaining": stress_immunity_penalty_remaining,
		"forced_unconscious_remaining": forced_unconscious_remaining,
		"is_dead": is_dead,
		"death_reason": death_reason,
		"bleeding_pressed": bleeding_pressed,
		"sleep_environment": sleep_environment,
		"activity": activity,
		"carry_ratio": carry_ratio,
		"terrain_noise_multiplier": terrain_noise_multiplier,
		"skills": skills.duplicate(true),
	}

func from_dict(data: Dictionary) -> void:
	satiety = float(data.get("satiety", 100.0))
	nutrition = float(data.get("nutrition", 100.0))
	hydration = float(data.get("hydration", 100.0))
	fatigue = float(data.get("fatigue", 0.0))
	awake_seconds = float(data.get("awake_seconds", 0.0))
	hp = float(data.get("hp", 100.0))
	bleeding = float(data.get("bleeding", 0.0))
	pain = float(data.get("pain", 0.0))
	plague = float(data.get("plague", 0.0))
	stress_load = float(data.get("stress_load", 0.0))
	if data.has("panic_other") or data.has("enemy_pressure_panic"):
		_panic_other = clampf(float(data.get("panic_other", 0.0)), 0.0, PANIC_MAX)
		enemy_pressure_panic = clampf(float(data.get("enemy_pressure_panic", 0.0)), 0.0, PANIC_MAX)
	else:
		# 旧存档只有总恐慌：视为非敌人压力部分，不伪造敌人压力上限。
		_panic_other = clampf(float(data.get("panic", 0.0)), 0.0, PANIC_MAX)
		enemy_pressure_panic = 0.0
	stress_burst_remaining = float(data.get("stress_burst_remaining", 0.0))
	hours_since_meal = float(data.get("hours_since_meal", 0.0))
	hours_since_drink = float(data.get("hours_since_drink", 0.0))
	injuries = data.get("injuries", { "leg": 0.0, "torso": 0.0, "head": 0.0 }).duplicate(true)
	permanent_leg_amputation = bool(data.get("permanent_leg_amputation", false))
	diseases = data.get("diseases", []).duplicate(true)
	plague_infected = bool(data.get("plague_infected", false))
	plague_active = bool(data.get("plague_active", false))
	plague_latent_remaining = float(data.get("plague_latent_remaining", 0.0))
	plague_medicine_remaining = float(data.get("plague_medicine_remaining", 0.0))
	plague_bad_conditions = bool(data.get("plague_bad_conditions", false))
	stress_burst_forced = bool(data.get("stress_burst_forced", false))
	stress_weakness_remaining = float(data.get("stress_weakness_remaining", 0.0))
	stress_immunity_penalty_remaining = float(data.get("stress_immunity_penalty_remaining", 0.0))
	forced_unconscious_remaining = float(data.get("forced_unconscious_remaining", 0.0))
	is_dead = bool(data.get("is_dead", false))
	death_reason = String(data.get("death_reason", ""))
	bleeding_pressed = bool(data.get("bleeding_pressed", false))
	sleep_environment = int(data.get("sleep_environment", SleepEnv.FIELD_EXPOSED))
	activity = int(data.get("activity", Activity.IDLE))
	carry_ratio = float(data.get("carry_ratio", 1.0))
	terrain_noise_multiplier = float(data.get("terrain_noise_multiplier", 1.0))
	skills = data.get("skills", skills).duplicate(true)
	_pending_segments.clear()
	_tick_accum = 0.0
	_sleeping_started = false
	_sleep_elapsed_seconds = 0.0
	_last_day = TimeManager.get_day()
	stats_changed.emit()

func reset_to_initial() -> void:
	satiety = 100.0
	nutrition = 100.0
	hydration = 100.0
	fatigue = 0.0
	awake_seconds = 0.0
	hp = 100.0
	bleeding = 0.0
	pain = 0.0
	plague = 0.0
	stress_load = 0.0
	_panic_other = 0.0
	enemy_pressure_panic = 0.0
	stress_burst_remaining = 0.0
	stress_burst_forced = false
	stress_weakness_remaining = 0.0
	stress_immunity_penalty_remaining = 0.0
	forced_unconscious_remaining = 0.0
	hours_since_meal = 0.0
	hours_since_drink = 0.0
	injuries = { "leg": 0.0, "torso": 0.0, "head": 0.0 }
	permanent_leg_amputation = false
	diseases = []
	plague_infected = false
	plague_active = false
	plague_latent_remaining = 0.0
	plague_medicine_remaining = 0.0
	plague_bad_conditions = false
	is_dead = false
	death_reason = ""
	bleeding_pressed = false
	sleep_environment = SleepEnv.FIELD_EXPOSED
	activity = Activity.IDLE
	carry_ratio = 1.0
	terrain_noise_multiplier = 1.0
	moving = false
	environmental_cold = false
	environmental_wet = false
	environmental_swamp = false
	environmental_heat = false
	_pending_segments.clear()
	_tick_accum = 0.0
	_satiety_sum = 0.0
	_satiety_hours = 0.0
	_sleeping_started = false
	_sleep_elapsed_seconds = 0.0
	_microsleep_timer = 0.0
	_low_hp_stress_day = -1
	_last_day = TimeManager.get_day()
	stats_changed.emit()
