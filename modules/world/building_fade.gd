extends Node

## 建筑整体半透明淡出：玩家走到建筑后方（被建筑遮挡）时，
## 建筑 Visual 平滑降到目标不透明度，玩家离开后恢复。
## 支持 Polygon2D 占位与 Sprite2D 贴图建筑；每帧扫描 fade_building 组，
## 因此测试地图延迟生成的建筑也会生效。

const FADE_ALPHA := 0.35        # 淡出目标不透明度
const FADE_SPEED := 5.0         # 每秒 alpha 变化速度
const SIDE_MARGIN := 20.0       # 水平判定容差（像素）

func _physics_process(delta: float) -> void:
	var player: Node2D = get_parent().get_node_or_null("Player") as Node2D
	if player == null:
		return
	var px: float = player.global_position.x
	var py: float = player.global_position.y
	for node in get_tree().get_nodes_in_group("fade_building"):
		if not (node is Node2D):
			continue
		var building: Node2D = node
		var visual: CanvasItem = _find_visual(building)
		if visual == null:
			continue
		var rect: Rect2 = _visual_rect(building, visual)
		# 玩家在建筑远侧（y 更小）且水平落在建筑宽度内，才会被遮挡
		var behind: bool = py < building.global_position.y
		var overlaps_x: bool = px >= rect.position.x - SIDE_MARGIN and px <= rect.end.x + SIDE_MARGIN
		var target_alpha: float = FADE_ALPHA if (behind and overlaps_x) else 1.0
		visual.modulate.a = move_toward(visual.modulate.a, target_alpha, FADE_SPEED * delta)

func _find_visual(building: Node2D) -> CanvasItem:
	var node: Node = building.get_node_or_null("Visual")
	if node is CanvasItem:
		return node as CanvasItem
	return null

func _visual_rect(building: Node2D, visual: CanvasItem) -> Rect2:
	if visual is Sprite2D:
		var sprite: Sprite2D = visual as Sprite2D
		if sprite == null or sprite.texture == null:
			return Rect2(building.global_position, Vector2.ZERO)
		var size: Vector2 = sprite.texture.get_size() * sprite.scale
		return Rect2(building.global_position + sprite.position - size * 0.5, size)
	if visual is Polygon2D:
		var poly: Polygon2D = visual as Polygon2D
		if poly == null:
			return Rect2(building.global_position, Vector2.ZERO)
		var aabb: Rect2 = _polygon_aabb(poly.polygon)
		return Rect2(building.global_position + poly.position + aabb.position, aabb.size)
	return Rect2(building.global_position, Vector2.ZERO)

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
