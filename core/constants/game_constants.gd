class_name GameConstants
extends RefCounted

## 全局常量：集中定义所有系统共享的度量基准，避免魔法数字散落。
## 纯常量类，无需实例化，通过 GameConstants.常量名 直接访问。

# ---- 时间基准 ----
## 正常时间倍率：现实 1 秒 = 游戏 24 秒
const TIME_SCALE_NORMAL := 24.0
## 睡眠时间倍率：正常流速的 10 倍，8 游戏小时约现实 2 分钟
const TIME_SCALE_SLEEP := 240.0
## 一个游戏日的秒数（24 小时）
const SECONDS_PER_GAME_DAY := 86400.0
## 状态结算周期（现实秒，对应游戏 12 秒）
const STATE_TICK_INTERVAL := 0.5
## 战役 tick 间隔（游戏分钟，对应现实 25 秒）
const CAMPAIGN_TICK_GAME_MINUTES := 10

# ---- 空间基准 ----
## 瓦片像素尺寸（正方形）
const TILE_SIZE_PX := 48
## 1 视觉米对应的像素数（1 瓦片视觉锚定 1 米）
const PIXELS_PER_VISUAL_METER := 48.0

# ---- 激活与半径（单位：瓦片 = 视觉米）----
## 实体激活半径（约 1.5 屏）
const ACTIVATION_RADIUS_TILES := 16.7

# ---- 基础移动速度（视觉米/现实秒）----
const SPEED_WALK := 1.3
const SPEED_CROUCH := 0.7
const SPEED_SPRINT := 4.5

# ---- 疲劳 ----
## 疲劳上限
const FATIGUE_MAX := 100.0
## 清醒基础疲劳累积（每游戏小时）
const FATIGUE_RATE_PER_HOUR := 2.5
## 睡眠债期间疲劳累积（清醒超 18 小时后，每游戏小时）
const FATIGUE_RATE_DEBT_PER_HOUR := 5.0
## 睡眠债阈值（连续清醒小时数）
const SLEEP_DEBT_THRESHOLD_HOURS := 18

# ---- 睡眠 ----
## 自然醒的小时数（睡到清晨该时刻）
const WAKE_HOUR := 6.0
## 完整睡眠的最低游戏小时数（达到即清零疲劳）
const FULL_SLEEP_HOURS := 3.0

# ---- 自动存档 ----
## 自动存档间隔（现实秒，10 分钟）
const AUTOSAVE_INTERVAL := 600.0
