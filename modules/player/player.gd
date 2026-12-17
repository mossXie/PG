extends CharacterBody2D

## 玩家角色：读取移动输入，平滑加减速，处理碰撞。
## Esc 暂停由 world 中的暂停菜单处理，本脚本不再监听 Esc。
## 手感参数均为 @export，可在检查器直接调整。

@export var max_speed: float = 220.0
@export var acceleration: float = 1200.0
@export var friction: float = 1400.0

func _physics_process(delta: float) -> void:
	# get_vector 已做归一化，斜向移动不会更快
	var input_dir := Input.get_vector("move_left", "move_right", "move_up", "move_down")
	if input_dir != Vector2.ZERO:
		velocity = velocity.move_toward(input_dir * max_speed, acceleration * delta)
	else:
		velocity = velocity.move_toward(Vector2.ZERO, friction * delta)
	move_and_slide()
