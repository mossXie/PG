extends Node

## 建筑整体半透明淡出：玩家走到建筑后方（被建筑遮挡）时，
## 建筑 Visual 平滑降到目标不透明度，玩家离开后恢复。
## 依据 GDD 视角规范（固定斜俯视、Y 轴深度排序、建筑正立面贴图）。

const FADE_ALPHA := 0.35        # 淡出目标不透明度
const FADE_SPEED := 5.0         # 每秒 alpha 变化速度
const SIDE_MARGIN := 20.0       # 水平判定容差（像素）

var _entries: Array = []

func _ready() -> void:
	for building in get_tree().get_nodes_in_group("fade_building"):
		var visual: Polygon2D = building.get_node("Visual")
		_entries.append({
			"building": building,
			"visual": visual,
			"local_rect": _polygon_aabb(visual.polygon),
		})

func _polygon_aabb(points: PackedVector2Array) -> Rect2:
	if points.is_empty():
		return Rect2()
	var min_p: Vector2 = points[0]
	var max_p: Vector2 = points[0]
	for p in points:
		min_p.x = min(min_p.x, p.x)
		min_p.y = min(min_p.y, p.y)
		max_p.x = max(max_p.x, p.x)
		max_p.y = max(max_p.y, p.y)
	return Rect2(min_p, max_p - min_p)

func _physics_process(delta: float) -> void:
	var player = owner.get_node("Player")
	var px: float = player.global_position.x
	var py: float = player.global_position.y
	for entry in _entries:
		var building = entry.building
		var visual = entry.visual
		var rect: Rect2 = Rect2(entry.local_rect.position + building.global_position, entry.local_rect.size)
		# 玩家在建筑远侧（y 更小）且水平落在建筑宽度内，才会被遮挡
		var behind: bool = py < building.global_position.y
		var overlaps_x: bool = px >= rect.position.x - SIDE_MARGIN and px <= rect.end.x + SIDE_MARGIN
		var target_alpha: float = FADE_ALPHA if (behind and overlaps_x) else 1.0
		visual.modulate.a = move_toward(visual.modulate.a, target_alpha, FADE_SPEED * delta)
