extends Node

## 临时工具：用 3D 骨架 + 简单军服模型预渲染 8 方向动画贴图。
## 运行后输出到 visual_check/render3d；由 Python 拼接成动画图集。
## 参考 1812 年式法国线列步兵（fusilier）。

const W := 192
const H := 288
const OUT_DIR := "C:/Users/Administrator/Desktop/神罚瘟疫/visual_check/render3d"
const PREVIEW_ONLY := true
const EXPORT_MARKERS := true

const ANIMS: Dictionary = {
	"idle": 6,
	"walk": 12,
	"run": 12,
	"crouch": 8,
}
# 行顺序与 ActorBody 的 8 向索引一致：0=右, 1=右下, 2=下, 3=左下, 4=左, 5=左上, 6=上, 7=右上
const YAWS: Array[float] = [
	PI / 2.0, PI / 4.0, 0.0, -PI / 4.0,
	-PI / 2.0, -3.0 * PI / 4.0, PI, 3.0 * PI / 4.0,
]

var _vp: SubViewport
var _camera: Camera3D
var _env: Environment
var _root: Node3D
var _pelvis: Node3D
var _torso: Node3D
var _hip_l: Node3D
var _hip_r: Node3D
var _knee_l: Node3D
var _knee_r: Node3D
var _ankle_l: Node3D
var _ankle_r: Node3D
var _shoulder_l: Node3D
var _shoulder_r: Node3D
var _elbow_l: Node3D
var _elbow_r: Node3D
var _musket: Node3D

var _mat_coat: StandardMaterial3D
var _mat_coat_dark: StandardMaterial3D
var _mat_white: StandardMaterial3D
var _mat_white_dirty: StandardMaterial3D
var _mat_red: StandardMaterial3D
var _mat_breeches: StandardMaterial3D
var _mat_black: StandardMaterial3D
var _mat_shako: StandardMaterial3D
var _mat_brass: StandardMaterial3D
var _mat_skin: StandardMaterial3D
var _mat_skin_dark: StandardMaterial3D
var _mat_hair: StandardMaterial3D
var _mat_pack: StandardMaterial3D
var _mat_roll: StandardMaterial3D
var _mat_wood: StandardMaterial3D
var _mat_metal: StandardMaterial3D
var _mat_bayonet: StandardMaterial3D

func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	_setup_viewport()
	await get_tree().process_frame
	var w: World3D = _vp.find_world_3d()
	print("world3d=", w)
	if w != null:
		w.environment = _env
	_build_materials()
	_build_rig()
	await get_tree().process_frame
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	if EXPORT_MARKERS:
		await _export_markers()
		get_tree().quit()
		return
	if PREVIEW_ONLY:
		await _render_previews()
	else:
		await _render_all()
	get_tree().quit()

# =====================================================================
# rendering setup
# =====================================================================

func _setup_viewport() -> void:
	_vp = SubViewport.new()
	_vp.size = Vector2i(W, H)
	_vp.transparent_bg = true
	_vp.own_world_3d = true
	_vp.msaa_3d = Viewport.MSAA_4X
	_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(_vp)

	_env = Environment.new()
	_env.background_mode = Environment.BG_CLEAR_COLOR
	_env.background_color = Color(0.0, 0.0, 0.0, 0.0)
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env.ambient_light_color = Color(0.62, 0.62, 0.60)
	_env.ambient_light_energy = 0.72

	_camera = Camera3D.new()
	_camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	_camera.size = 2.45
	_camera.position = Vector3(0.0, 2.75, 4.9)
	_vp.add_child(_camera)
	_camera.look_at_from_position(Vector3(0.0, 2.75, 4.9), Vector3(0.0, 1.0, 0.0), Vector3.UP)
	_camera.make_current()

	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-35.0, -32.0, 0.0)
	key.light_energy = 1.35
	key.light_color = Color(1.0, 0.94, 0.84)
	key.shadow_enabled = true
	_vp.add_child(key)

	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-22.0, 145.0, 0.0)
	fill.light_energy = 0.42
	fill.light_color = Color(0.68, 0.78, 0.94)
	_vp.add_child(fill)

# =====================================================================
# materials / mesh helpers
# =====================================================================

func _mat(color: Color, roughness: float = 0.85, metallic: float = 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = roughness
	m.metallic = metallic
	return m

func _build_materials() -> void:
	_mat_coat = _mat(Color(0.125, 0.18, 0.27), 0.92)
	_mat_coat_dark = _mat(Color(0.085, 0.125, 0.19), 0.92)
	_mat_white = _mat(Color(0.68, 0.64, 0.53), 0.9)
	_mat_white_dirty = _mat(Color(0.53, 0.49, 0.39), 0.93)
	_mat_red = _mat(Color(0.43, 0.13, 0.10), 0.9)
	_mat_breeches = _mat(Color(0.58, 0.54, 0.45), 0.93)
	_mat_black = _mat(Color(0.018, 0.016, 0.014), 0.95)
	_mat_shako = _mat(Color(0.028, 0.025, 0.022), 0.86)
	_mat_brass = _mat(Color(0.55, 0.39, 0.14), 0.45, 0.55)
	_mat_skin = _mat(Color(0.53, 0.39, 0.28), 0.86)
	_mat_skin_dark = _mat(Color(0.38, 0.27, 0.19), 0.86)
	_mat_hair = _mat(Color(0.055, 0.04, 0.03), 0.9)
	_mat_pack = _mat(Color(0.21, 0.14, 0.09), 0.94)
	_mat_roll = _mat(Color(0.42, 0.36, 0.25), 0.93)
	_mat_wood = _mat(Color(0.17, 0.10, 0.055), 0.72)
	_mat_metal = _mat(Color(0.42, 0.43, 0.40), 0.38, 0.7)
	_mat_bayonet = _mat(Color(0.65, 0.67, 0.63), 0.25, 0.8)
	# 布料 / 旧皮革的细颗粒脏污（仅乘在 albedo 上）
	var cloth: NoiseTexture2D = _make_cloth_noise()
	for m in [_mat_coat, _mat_coat_dark, _mat_white, _mat_white_dirty, _mat_red, _mat_breeches, _mat_pack, _mat_roll, _mat_black, _mat_shako]:
		m.albedo_texture = cloth

func _make_cloth_noise() -> NoiseTexture2D:
	var n := FastNoiseLite.new()
	n.seed = 1812
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 0.11
	n.fractal_octaves = 4
	var tex := NoiseTexture2D.new()
	tex.noise = n
	tex.width = 128
	tex.height = 128
	tex.seamless = true
	tex.generate_mipmaps = true
	var ramp := Gradient.new()
	ramp.set_color(0, Color(0.72, 0.72, 0.72, 1.0))
	ramp.set_color(1, Color(1.0, 1.0, 1.0, 1.0))
	tex.color_ramp = ramp
	return tex

func _add_mesh(parent: Node3D, mesh: Mesh, mat: Material, pos: Vector3, rot_deg: Vector3 = Vector3.ZERO, scl: Vector3 = Vector3.ONE, node_name: String = "Mesh") -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.scale = scl
	mi.name = node_name
	parent.add_child(mi)
	return mi

func _capsule(parent: Node3D, radius: float, height: float, mat: Material, pos: Vector3, rot_deg: Vector3 = Vector3.ZERO, scl: Vector3 = Vector3.ONE, node_name: String = "Capsule") -> MeshInstance3D:
	var mesh := CapsuleMesh.new()
	mesh.radius = radius
	mesh.height = height
	mesh.radial_segments = 16
	mesh.rings = 6
	return _add_mesh(parent, mesh, mat, pos, rot_deg, scl, node_name)

func _sphere(parent: Node3D, radius: float, mat: Material, pos: Vector3, node_name: String = "Sphere") -> MeshInstance3D:
	var mesh := SphereMesh.new()
	mesh.radius = radius
	mesh.height = radius * 2.0
	mesh.radial_segments = 20
	mesh.rings = 10
	return _add_mesh(parent, mesh, mat, pos, Vector3.ZERO, Vector3.ONE, node_name)

func _cylinder(parent: Node3D, top_radius: float, bottom_radius: float, height: float, mat: Material, pos: Vector3, rot_deg: Vector3 = Vector3.ZERO, scl: Vector3 = Vector3.ONE, node_name: String = "Cylinder") -> MeshInstance3D:
	var mesh := CylinderMesh.new()
	mesh.top_radius = top_radius
	mesh.bottom_radius = bottom_radius
	mesh.height = height
	mesh.radial_segments = 24
	mesh.rings = 1
	return _add_mesh(parent, mesh, mat, pos, rot_deg, scl, node_name)

func _box(parent: Node3D, size: Vector3, mat: Material, pos: Vector3, rot_deg: Vector3 = Vector3.ZERO, node_name: String = "Box") -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	return _add_mesh(parent, mesh, mat, pos, rot_deg, Vector3.ONE, node_name)

# =====================================================================
# rig
# =====================================================================

func _build_rig() -> void:
	_root = Node3D.new()
	_root.name = "ActorRoot"
	_vp.add_child(_root)

	_pelvis = Node3D.new()
	_pelvis.name = "Pelvis"
	_pelvis.position = Vector3(0.0, 0.92, 0.0)
	_root.add_child(_pelvis)

	_torso = Node3D.new()
	_torso.name = "Torso"
	_torso.position = Vector3(0.0, 0.26, 0.0)
	_pelvis.add_child(_torso)

	_build_torso()
	_build_head()
	_build_arms()
	_build_legs()
	_build_musket()

func _build_torso() -> void:
	# torso coat
	_cylinder(_torso, 0.20, 0.165, 0.50, _mat_coat, Vector3(0.0, 0.0, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.72), "TorsoMesh")
	# rounded shoulder yoke
	_capsule(_torso, 0.075, 0.47, _mat_coat, Vector3(0.0, 0.245, 0.0), Vector3(0.0, 0.0, 90.0), Vector3(1.0, 1.0, 0.8), "ShoulderYoke")
	# short blue coat skirt
	_cylinder(_torso, 0.175, 0.215, 0.17, _mat_coat, Vector3(0.0, -0.325, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.78), "CoatSkirt")
	# white turnbacks at the back
	_box(_torso, Vector3(0.075, 0.14, 0.012), _mat_white, Vector3(-0.095, -0.32, -0.155), Vector3(0.0, 0.0, 8.0), "TurnbackL")
	_box(_torso, Vector3(0.075, 0.14, 0.012), _mat_white, Vector3(0.095, -0.32, -0.155), Vector3(0.0, 0.0, -8.0), "TurnbackR")
	# white waist belt + brass buckle
	_cylinder(_torso, 0.177, 0.177, 0.045, _mat_white, Vector3(0.0, -0.20, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.76), "WaistBelt")
	_box(_torso, Vector3(0.075, 0.055, 0.018), _mat_brass, Vector3(0.0, -0.20, 0.138), Vector3.ZERO, "BeltBuckle")
	# cartridge box on right hip
	_box(_torso, Vector3(0.115, 0.075, 0.065), _mat_black, Vector3(0.20, -0.20, 0.015), Vector3.ZERO, "CartridgeBox")
	_box(_torso, Vector3(0.035, 0.025, 0.012), _mat_brass, Vector3(0.20, -0.19, 0.052), Vector3.ZERO, "CartridgeBuckle")

	# white lapels
	_box(_torso, Vector3(0.070, 0.34, 0.018), _mat_white, Vector3(-0.074, 0.015, 0.145), Vector3.ZERO, "LapelL")
	_box(_torso, Vector3(0.070, 0.34, 0.018), _mat_white, Vector3(0.074, 0.015, 0.145), Vector3.ZERO, "LapelR")
	# red piping on lapel edges
	_box(_torso, Vector3(0.013, 0.34, 0.014), _mat_red, Vector3(-0.036, 0.015, 0.155), Vector3.ZERO, "PipingL")
	_box(_torso, Vector3(0.013, 0.34, 0.014), _mat_red, Vector3(0.036, 0.015, 0.155), Vector3.ZERO, "PipingR")
	# white crossbelts
	_box(_torso, Vector3(0.045, 0.48, 0.017), _mat_white, Vector3(0.0, 0.02, 0.158), Vector3(0.0, 0.0, 38.0), "CrossbeltA")
	_box(_torso, Vector3(0.045, 0.48, 0.017), _mat_white, Vector3(0.0, 0.02, 0.166), Vector3(0.0, 0.0, -38.0), "CrossbeltB")
	# brass buttons down the front
	for y in [-0.14, -0.09, -0.04, 0.01, 0.06, 0.11, 0.16]:
		_sphere(_torso, 0.012, _mat_brass, Vector3(-0.021, y, 0.166), "ButtonL")
		_sphere(_torso, 0.012, _mat_brass, Vector3(0.021, y, 0.166), "ButtonR")

	# red collar around the neck
	_cylinder(_torso, 0.095, 0.10, 0.060, _mat_red, Vector3(0.0, 0.315, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.85), "Collar")
	# knapsack and rolled greatcoat
	_box(_torso, Vector3(0.34, 0.30, 0.16), _mat_pack, Vector3(0.0, 0.015, -0.175), Vector3.ZERO, "Knapsack")
	_box(_torso, Vector3(0.28, 0.035, 0.08), _mat_white_dirty, Vector3(0.0, 0.18, -0.24), Vector3.ZERO, "PackStrapTop")
	_cylinder(_torso, 0.066, 0.066, 0.38, _mat_roll, Vector3(0.0, 0.22, -0.17), Vector3(0.0, 0.0, 90.0), Vector3.ONE, "GreatcoatRoll")
	_box(_torso, Vector3(0.035, 0.24, 0.015), _mat_white, Vector3(-0.115, 0.10, 0.145), Vector3.ZERO, "ShoulderStrapL")
	_box(_torso, Vector3(0.035, 0.24, 0.015), _mat_white, Vector3(0.115, 0.10, 0.145), Vector3.ZERO, "ShoulderStrapR")
	# blue shoulder straps with red piping (fusilier epaulettes)
	_box(_torso, Vector3(0.15, 0.022, 0.09), _mat_coat, Vector3(-0.225, 0.295, 0.0), Vector3.ZERO, "EpauletteL")
	_box(_torso, Vector3(0.15, 0.022, 0.09), _mat_coat, Vector3(0.225, 0.295, 0.0), Vector3.ZERO, "EpauletteR")
	_box(_torso, Vector3(0.155, 0.010, 0.095), _mat_red, Vector3(-0.225, 0.307, 0.0), Vector3.ZERO, "EpauletteTrimL")
	_box(_torso, Vector3(0.155, 0.010, 0.095), _mat_red, Vector3(0.225, 0.307, 0.0), Vector3.ZERO, "EpauletteTrimR")
	# bayonet scabbard on the left hip
	_box(_torso, Vector3(0.030, 0.34, 0.025), _mat_black, Vector3(-0.185, -0.27, -0.02), Vector3(0.0, 0.0, 14.0), "BayonetScabbard")
	_box(_torso, Vector3(0.036, 0.03, 0.030), _mat_brass, Vector3(-0.146, -0.115, -0.02), Vector3(0.0, 0.0, 14.0), "ScabbardThroat")

func _build_head() -> void:
	# neck
	_cylinder(_torso, 0.045, 0.05, 0.12, _mat_skin_dark, Vector3(0.0, 0.36, 0.0), Vector3.ZERO, Vector3.ONE, "Neck")
	# skull
	_sphere(_torso, 0.105, _mat_skin, Vector3(0.0, 0.50, 0.0), "Head")
	# hair cap (slightly larger, shifted back, leaves face visible)
	_sphere(_torso, 0.11, _mat_hair, Vector3(0.0, 0.505, -0.022), "Hair")
	# ears
	_sphere(_torso, 0.022, _mat_skin_dark, Vector3(-0.102, 0.50, 0.0), "EarL")
	_sphere(_torso, 0.022, _mat_skin_dark, Vector3(0.102, 0.50, 0.0), "EarR")
	# eyes, nose, mouth
	_sphere(_torso, 0.012, _mat_black, Vector3(-0.035, 0.523, 0.098), "EyeL")
	_sphere(_torso, 0.012, _mat_black, Vector3(0.035, 0.523, 0.098), "EyeR")
	_box(_torso, Vector3(0.040, 0.008, 0.010), _mat_hair, Vector3(-0.035, 0.542, 0.100), Vector3.ZERO, "BrowL")
	_box(_torso, Vector3(0.040, 0.008, 0.010), _mat_hair, Vector3(0.035, 0.542, 0.100), Vector3.ZERO, "BrowR")
	_sphere(_torso, 0.017, _mat_skin_dark, Vector3(0.0, 0.489, 0.108), "Nose")
	_box(_torso, Vector3(0.045, 0.006, 0.01), _mat_skin_dark, Vector3(0.0, 0.452, 0.100), Vector3.ZERO, "Mouth")
	_box(_torso, Vector3(0.050, 0.008, 0.010), _mat_hair, Vector3(0.0, 0.466, 0.103), Vector3.ZERO, "Mustache")
	# sideburns
	_box(_torso, Vector3(0.018, 0.055, 0.03), _mat_hair, Vector3(-0.090, 0.495, 0.055), Vector3.ZERO, "SideburnL")
	_box(_torso, Vector3(0.018, 0.055, 0.03), _mat_hair, Vector3(0.090, 0.495, 0.055), Vector3.ZERO, "SideburnR")

	# shako
	_cylinder(_torso, 0.098, 0.106, 0.20, _mat_shako, Vector3(0.0, 0.67, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.92), "Shako")
	_cylinder(_torso, 0.108, 0.108, 0.022, _mat_shako, Vector3(0.0, 0.588, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.92), "ShakoBand")
	_box(_torso, Vector3(0.17, 0.012, 0.10), _mat_shako, Vector3(0.0, 0.582, 0.075), Vector3(-8.0, 0.0, 0.0), "ShakoVisor")
	# brass plate and eagle hint
	_box(_torso, Vector3(0.072, 0.095, 0.015), _mat_brass, Vector3(0.0, 0.665, 0.100), Vector3.ZERO, "ShakoPlate")
	_box(_torso, Vector3(0.036, 0.036, 0.012), _mat_brass, Vector3(0.0, 0.665, 0.111), Vector3.ZERO, "ShakoEagle")
	# white shako cord
	_cylinder(_torso, 0.104, 0.104, 0.012, _mat_white, Vector3(0.0, 0.755, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.92), "ShakoCord")
	# red pompom
	_sphere(_torso, 0.043, _mat_red, Vector3(0.0, 0.82, 0.0), "Pompom")
	# chinstrap
	_box(_torso, Vector3(0.014, 0.16, 0.015), _mat_shako, Vector3(-0.095, 0.57, 0.035), Vector3(0.0, 0.0, 8.0), "ChinstrapL")
	_box(_torso, Vector3(0.014, 0.16, 0.015), _mat_shako, Vector3(0.095, 0.57, 0.035), Vector3(0.0, 0.0, -8.0), "ChinstrapR")

func _build_arms() -> void:
	# left arm (x negative)
	_shoulder_l = Node3D.new()
	_shoulder_l.name = "ShoulderL"
	_shoulder_l.position = Vector3(-0.225, 0.235, 0.0)
	_torso.add_child(_shoulder_l)
	_sphere(_shoulder_l, 0.064, _mat_coat, Vector3.ZERO, "ShoulderCapL")
	_capsule(_shoulder_l, 0.055, 0.33, _mat_coat, Vector3(0.0, -0.145, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.94), "UpperArmL")
	_elbow_l = Node3D.new()
	_elbow_l.name = "ElbowL"
	_elbow_l.position = Vector3(0.0, -0.28, 0.0)
	_shoulder_l.add_child(_elbow_l)
	_sphere(_elbow_l, 0.052, _mat_coat, Vector3.ZERO, "ElbowCapL")
	_capsule(_elbow_l, 0.046, 0.30, _mat_coat, Vector3(0.0, -0.13, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.94), "ForearmL")
	_cylinder(_elbow_l, 0.052, 0.052, 0.060, _mat_red, Vector3(0.0, -0.235, 0.0), Vector3.ZERO, Vector3.ONE, "CuffL")
	_sphere(_elbow_l, 0.043, _mat_skin, Vector3(0.0, -0.295, 0.0), "HandL")

	# right arm (x positive)
	_shoulder_r = Node3D.new()
	_shoulder_r.name = "ShoulderR"
	_shoulder_r.position = Vector3(0.225, 0.235, 0.0)
	_torso.add_child(_shoulder_r)
	_sphere(_shoulder_r, 0.064, _mat_coat, Vector3.ZERO, "ShoulderCapR")
	_capsule(_shoulder_r, 0.055, 0.33, _mat_coat, Vector3(0.0, -0.145, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.94), "UpperArmR")
	_elbow_r = Node3D.new()
	_elbow_r.name = "ElbowR"
	_elbow_r.position = Vector3(0.0, -0.28, 0.0)
	_shoulder_r.add_child(_elbow_r)
	_sphere(_elbow_r, 0.052, _mat_coat, Vector3.ZERO, "ElbowCapR")
	_capsule(_elbow_r, 0.046, 0.30, _mat_coat, Vector3(0.0, -0.13, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.94), "ForearmR")
	_cylinder(_elbow_r, 0.052, 0.052, 0.060, _mat_red, Vector3(0.0, -0.235, 0.0), Vector3.ZERO, Vector3.ONE, "CuffR")
	_sphere(_elbow_r, 0.043, _mat_skin, Vector3(0.0, -0.295, 0.0), "HandR")

func _build_legs() -> void:
	# left leg
	_hip_l = Node3D.new()
	_hip_l.name = "HipL"
	_hip_l.position = Vector3(-0.10, 0.0, 0.0)
	_pelvis.add_child(_hip_l)
	_sphere(_hip_l, 0.08, _mat_breeches, Vector3.ZERO, "HipCapL")
	_capsule(_hip_l, 0.077, 0.48, _mat_breeches, Vector3(0.0, -0.22, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.92), "ThighL")
	_knee_l = Node3D.new()
	_knee_l.name = "KneeL"
	_knee_l.position = Vector3(0.0, -0.44, 0.0)
	_hip_l.add_child(_knee_l)
	_sphere(_knee_l, 0.062, _mat_white_dirty, Vector3.ZERO, "KneeCapL")
	_capsule(_knee_l, 0.060, 0.42, _mat_black, Vector3(0.0, -0.20, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.95), "ShinL")
	_cylinder(_knee_l, 0.061, 0.061, 0.045, _mat_black, Vector3(0.0, -0.015, 0.0), Vector3.ZERO, Vector3.ONE, "KneeBandL")
	_ankle_l = Node3D.new()
	_ankle_l.name = "AnkleL"
	_ankle_l.position = Vector3(0.0, -0.40, 0.0)
	_knee_l.add_child(_ankle_l)
	_box(_ankle_l, Vector3(0.105, 0.085, 0.24), _mat_black, Vector3(0.0, -0.042, 0.05), Vector3.ZERO, "BootL")
	_sphere(_ankle_l, 0.055, _mat_black, Vector3(0.0, -0.02, 0.0), "HeelL")
	for yy in [-0.07, -0.14, -0.21, -0.28, -0.35]:
		_sphere(_knee_l, 0.010, _mat_brass, Vector3(0.0, yy, 0.060), "GaiterButtonL")

	# right leg
	_hip_r = Node3D.new()
	_hip_r.name = "HipR"
	_hip_r.position = Vector3(0.10, 0.0, 0.0)
	_pelvis.add_child(_hip_r)
	_sphere(_hip_r, 0.08, _mat_breeches, Vector3.ZERO, "HipCapR")
	_capsule(_hip_r, 0.077, 0.48, _mat_breeches, Vector3(0.0, -0.22, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.92), "ThighR")
	_knee_r = Node3D.new()
	_knee_r.name = "KneeR"
	_knee_r.position = Vector3(0.0, -0.44, 0.0)
	_hip_r.add_child(_knee_r)
	_sphere(_knee_r, 0.062, _mat_white_dirty, Vector3.ZERO, "KneeCapR")
	_capsule(_knee_r, 0.060, 0.42, _mat_black, Vector3(0.0, -0.20, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.95), "ShinR")
	_cylinder(_knee_r, 0.061, 0.061, 0.045, _mat_black, Vector3(0.0, -0.015, 0.0), Vector3.ZERO, Vector3.ONE, "KneeBandR")
	_ankle_r = Node3D.new()
	_ankle_r.name = "AnkleR"
	_ankle_r.position = Vector3(0.0, -0.40, 0.0)
	_knee_r.add_child(_ankle_r)
	_box(_ankle_r, Vector3(0.105, 0.085, 0.24), _mat_black, Vector3(0.0, -0.042, 0.05), Vector3.ZERO, "BootR")
	_sphere(_ankle_r, 0.055, _mat_black, Vector3(0.0, -0.02, 0.0), "HeelR")
	for yy in [-0.07, -0.14, -0.21, -0.28, -0.35]:
		_sphere(_knee_r, 0.010, _mat_brass, Vector3(0.0, yy, 0.060), "GaiterButtonR")

	# white waist / seat under the coat
	_sphere(_pelvis, 0.16, _mat_breeches, Vector3(0.0, 0.02, 0.0), "BreechesSeat")
	_cylinder(_pelvis, 0.155, 0.155, 0.09, _mat_breeches, Vector3(0.0, 0.06, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.8), "BreechesWaist")

func _build_musket() -> void:
	_musket = Node3D.new()
	_musket.name = "MusketRig"
	_root.add_child(_musket)
	# wooden stock
	_cylinder(_musket, 0.020, 0.024, 1.05, _mat_wood, Vector3(-0.31, 0.67, 0.05), Vector3.ZERO, Vector3(1.0, 1.0, 0.9), "Stock")
	# steel barrel
	_cylinder(_musket, 0.011, 0.012, 0.85, _mat_metal, Vector3(-0.31, 1.43, 0.05), Vector3.ZERO, Vector3(1.0, 1.0, 0.9), "Barrel")
	# bayonet
	_cylinder(_musket, 0.004, 0.007, 0.26, _mat_bayonet, Vector3(-0.31, 1.94, 0.05), Vector3.ZERO, Vector3(1.0, 1.0, 0.8), "Bayonet")
	# brass bands
	_cylinder(_musket, 0.027, 0.027, 0.030, _mat_brass, Vector3(-0.31, 0.88, 0.05), Vector3.ZERO, Vector3.ONE, "Band1")
	_cylinder(_musket, 0.025, 0.025, 0.030, _mat_brass, Vector3(-0.31, 1.20, 0.05), Vector3.ZERO, Vector3.ONE, "Band2")
	# trigger guard / butt
	_box(_musket, Vector3(0.06, 0.14, 0.035), _mat_wood, Vector3(-0.31, 0.12, 0.05), Vector3.ZERO, "Butt")
	_box(_musket, Vector3(0.045, 0.012, 0.02), _mat_metal, Vector3(-0.31, 0.95, 0.08), Vector3.ZERO, "TriggerGuard")

# =====================================================================
# animation
# =====================================================================

const THIGH_LEN := 0.44
const SHIN_LEN := 0.40
const ANKLE_REST_Y := 0.08

func _set_pose(anim: String, index: int) -> void:
	var n: int = int(ANIMS[anim])
	var cycle: float = float(index) / float(n)
	var phase: float = TAU * cycle
	var stride_amp := 0.0
	var step_height := 0.0
	var stance_fraction := 1.0
	var hip_drop := 0.0
	var bob := 0.0
	var amp_arm := 0.0
	var elbow_bend := 0.12
	var lean := 0.0
	var sway := 0.0
	var twist := 0.0
	match anim:
		"idle":
			amp_arm = 0.014
			elbow_bend = 0.20
			sway = 0.006
			twist = 0.005
			bob = -0.005 * (0.5 - 0.5 * cos(phase))
		"walk":
			stride_amp = 0.14
			step_height = 0.085
			stance_fraction = 0.62
			hip_drop = 0.025
			amp_arm = 0.32
			elbow_bend = 0.25
			lean = 0.035
			sway = 0.025
			twist = 0.07
			bob = -0.008 * (0.5 - 0.5 * cos(phase * 2.0))
		"run":
			stride_amp = 0.24
			step_height = 0.16
			stance_fraction = 0.42
			hip_drop = 0.055
			amp_arm = 0.72
			elbow_bend = 1.05
			lean = 0.17
			sway = 0.04
			twist = 0.14
			bob = -0.010 * (0.5 - 0.5 * cos(phase * 2.0))
		"crouch":
			stride_amp = 0.08
			step_height = 0.05
			stance_fraction = 0.62
			hip_drop = 0.13
			amp_arm = 0.18
			elbow_bend = 0.85
			lean = 0.22
			sway = 0.015
			twist = 0.04
			bob = -0.005 * (0.5 - 0.5 * cos(phase))

	var hip_height: float = 0.92 - hip_drop + bob
	_pelvis.position = Vector3(0.0, hip_height, 0.0)
	_torso.rotation = Vector3(lean, twist * sin(phase), sway * sin(phase))

	var left_target: Dictionary = _foot_target(cycle, stride_amp, step_height, stance_fraction)
	var right_target: Dictionary = _foot_target(cycle + 0.5, stride_amp, step_height, stance_fraction)
	_solve_leg(_hip_l, _knee_l, _ankle_l, hip_height, float(left_target["z"]), ANKLE_REST_Y + float(left_target["lift"]), float(left_target["pitch"]))
	_solve_leg(_hip_r, _knee_r, _ankle_r, hip_height, float(right_target["z"]), ANKLE_REST_Y + float(right_target["lift"]), float(right_target["pitch"]))

	# 持枪臂（画面左侧）小幅摆动，另一臂摆动；与腿部反向
	var arm_phase: float = cos(phase)
	_shoulder_l.rotation = Vector3(amp_arm * arm_phase * 0.15, 0.0, -0.06)
	_shoulder_r.rotation = Vector3(-amp_arm * arm_phase, 0.0, 0.06)
	_elbow_l.rotation = Vector3(-min(elbow_bend, 0.55), 0.0, 0.0)
	_elbow_r.rotation = Vector3(-elbow_bend, 0.0, 0.0)

## 一个步态周期内的脚踝目标：支撑期脚向后滑、摆动期向前抬脚并脚尖上扬。
func _foot_target(cycle_phase: float, stride_amp: float, step_height: float, stance_fraction: float) -> Dictionary:
	var p: float = fposmod(cycle_phase, 1.0)
	var z := 0.0
	var lift := 0.0
	var pitch := 0.0
	if p < stance_fraction:
		var u: float = p / stance_fraction
		z = lerp(stride_amp, -stride_amp, u)
		if u > 0.82:
			pitch = 0.16 * ((u - 0.82) / 0.18)
	else:
		var u2: float = (p - stance_fraction) / max(0.001, 1.0 - stance_fraction)
		z = lerp(-stride_amp, stride_amp, smoothstep(0.0, 1.0, u2))
		lift = sin(PI * u2) * step_height
		pitch = -0.20 * sin(PI * u2)
	return { "z": z, "lift": lift, "pitch": pitch }

## 两段腿的平面 IK：给定脚踝目标 z/y 和脚掌俯仰，求髋/膝/踝角度。
func _solve_leg(hip: Node3D, knee: Node3D, ankle: Node3D, hip_height: float, target_z: float, target_y: float, foot_pitch: float) -> void:
	var dz: float = target_z
	var dy: float = target_y - hip_height
	var d: float = sqrt(dz * dz + dy * dy)
	var max_d: float = THIGH_LEN + SHIN_LEN - 0.003
	if d > max_d:
		var f: float = max_d / d
		dz *= f
		dy *= f
		d = max_d
	var cos_bend: float = clamp((d * d - THIGH_LEN * THIGH_LEN - SHIN_LEN * SHIN_LEN) / (2.0 * THIGH_LEN * SHIN_LEN), -1.0, 1.0)
	var bend: float = acos(cos_bend)
	var gamma: float = atan2(dz, -dy)
	var delta: float = atan2(SHIN_LEN * sin(bend), THIGH_LEN + SHIN_LEN * cos(bend))
	var alpha: float = gamma + delta
	var hip_rot: float = -alpha
	hip.rotation = Vector3(hip_rot, 0.0, 0.0)
	knee.rotation = Vector3(bend, 0.0, 0.0)
	ankle.rotation = Vector3(foot_pitch - (hip_rot + bend), 0.0, 0.0)

# =====================================================================
# capture
# =====================================================================

func _capture(path: String) -> void:
	await RenderingServer.frame_post_draw
	var img: Image = _vp.get_texture().get_image()
	img.save_png(path)

func _render_previews() -> void:
	for d in range(8):
		_root.rotation.y = YAWS[d]
		_set_pose("idle", 0)
		await get_tree().process_frame
		await _capture(OUT_DIR + "/preview_idle_%d.png" % d)
		print("preview ", d)

func _render_all() -> void:
	# 校准帧：隐藏火枪，测纯人体高度与脚底基线
	for d in range(1):
		_root.rotation.y = YAWS[d]
		_musket.visible = false
		_set_pose("idle", 0)
		await get_tree().process_frame
		await _capture(OUT_DIR + "/calibration.png")
		_musket.visible = true
	for anim in ANIMS.keys():
		for d in range(8):
			_root.rotation.y = YAWS[d]
			for i in range(int(ANIMS[anim])):
				_set_pose(anim, i)
				await get_tree().process_frame
				await _capture(OUT_DIR + "/%s_%d_%d.png" % [anim, d, i])
		print("rendered ", anim)

# =====================================================================
# 2D marker export (pose reference only; no 3D images used in game)
# =====================================================================

func _mark(points: Dictionary, key: String, world_pos: Vector3) -> void:
	var screen: Vector2 = _camera.unproject_position(world_pos)
	var cam_space: Vector3 = _camera.global_transform.affine_inverse() * world_pos
	points[key] = [float(screen.x), float(screen.y), float(-cam_space.z)]

func _torso_p(torso_pt: Vector3) -> Vector3:
	return _torso.to_global(torso_pt)

func _root_p(local: Vector3) -> Vector3:
	return _root.to_global(local)

func _collect_markers() -> Dictionary:
	var pts: Dictionary = {}
	_mark(pts, "root", _root_p(Vector3.ZERO))
	_mark(pts, "pelvis", _pelvis.global_position)
	_mark(pts, "torso", _torso.global_position)
	_mark(pts, "neck", _torso_p(Vector3(0.0, 0.36, 0.0)))
	_mark(pts, "head", _torso_p(Vector3(0.0, 0.50, 0.0)))
	_mark(pts, "head_front", _torso_p(Vector3(0.0, 0.49, 0.10)))
	_mark(pts, "head_back", _torso_p(Vector3(0.0, 0.50, -0.10)))
	_mark(pts, "shako_top", _torso_p(Vector3(0.0, 0.86, 0.0)))
	_mark(pts, "shako_front", _torso_p(Vector3(0.0, 0.66, 0.11)))
	_mark(pts, "shoulder_l", _shoulder_l.global_position)
	_mark(pts, "shoulder_r", _shoulder_r.global_position)
	_mark(pts, "elbow_l", _elbow_l.global_position)
	_mark(pts, "elbow_r", _elbow_r.global_position)
	_mark(pts, "hand_l", _elbow_l.to_global(Vector3(0.0, -0.295, 0.0)))
	_mark(pts, "hand_r", _elbow_r.to_global(Vector3(0.0, -0.295, 0.0)))
	_mark(pts, "hip_l", _hip_l.global_position)
	_mark(pts, "hip_r", _hip_r.global_position)
	_mark(pts, "knee_l", _knee_l.global_position)
	_mark(pts, "knee_r", _knee_r.global_position)
	_mark(pts, "ankle_l", _ankle_l.global_position)
	_mark(pts, "ankle_r", _ankle_r.global_position)
	_mark(pts, "toe_l", _ankle_l.to_global(Vector3(0.0, -0.04, 0.17)))
	_mark(pts, "toe_r", _ankle_r.to_global(Vector3(0.0, -0.04, 0.17)))
	_mark(pts, "heel_l", _ankle_l.to_global(Vector3(0.0, -0.035, -0.06)))
	_mark(pts, "heel_r", _ankle_r.to_global(Vector3(0.0, -0.035, -0.06)))
	# torso anchors for 2D layered clothing
	_mark(pts, "chest_front", _torso_p(Vector3(0.0, 0.10, 0.15)))
	_mark(pts, "chest_back", _torso_p(Vector3(0.0, 0.10, -0.15)))
	_mark(pts, "chest_l", _torso_p(Vector3(-0.18, 0.06, 0.0)))
	_mark(pts, "chest_r", _torso_p(Vector3(0.18, 0.06, 0.0)))
	_mark(pts, "waist_l", _torso_p(Vector3(-0.15, -0.20, 0.0)))
	_mark(pts, "waist_r", _torso_p(Vector3(0.15, -0.20, 0.0)))
	_mark(pts, "coat_l", _torso_p(Vector3(-0.21, -0.34, 0.0)))
	_mark(pts, "coat_r", _torso_p(Vector3(0.21, -0.34, 0.0)))
	_mark(pts, "yoke_l", _torso_p(Vector3(-0.225, 0.245, 0.0)))
	_mark(pts, "yoke_r", _torso_p(Vector3(0.225, 0.245, 0.0)))
	_mark(pts, "yoke_front", _torso_p(Vector3(0.0, 0.245, 0.12)))
	_mark(pts, "yoke_back", _torso_p(Vector3(0.0, 0.245, -0.12)))
	_mark(pts, "waist_front", _torso_p(Vector3(0.0, -0.20, 0.14)))
	_mark(pts, "waist_back", _torso_p(Vector3(0.0, -0.20, -0.14)))
	_mark(pts, "coat_front", _torso_p(Vector3(0.0, -0.34, 0.11)))
	_mark(pts, "coat_back", _torso_p(Vector3(0.0, -0.34, -0.11)))
	_mark(pts, "lapel_lt", _torso_p(Vector3(-0.11, 0.16, 0.145)))
	_mark(pts, "lapel_lb", _torso_p(Vector3(-0.075, -0.17, 0.145)))
	_mark(pts, "lapel_rt", _torso_p(Vector3(0.11, 0.16, 0.145)))
	_mark(pts, "lapel_rb", _torso_p(Vector3(0.075, -0.17, 0.145)))
	_mark(pts, "belt_l", _torso_p(Vector3(-0.16, -0.20, 0.10)))
	_mark(pts, "belt_r", _torso_p(Vector3(0.16, -0.20, 0.10)))
	_mark(pts, "buckle", _torso_p(Vector3(0.0, -0.20, 0.145)))
	_mark(pts, "cartridge_box", _torso_p(Vector3(0.205, -0.21, 0.075)))
	_mark(pts, "scabbard_top", _torso_p(Vector3(-0.195, -0.12, 0.02)))
	_mark(pts, "scabbard_bottom", _torso_p(Vector3(-0.245, -0.52, 0.0)))
	_mark(pts, "pocket_l", _torso_p(Vector3(-0.115, -0.16, 0.145)))
	_mark(pts, "pocket_r", _torso_p(Vector3(0.115, -0.16, 0.145)))
	_mark(pts, "canteen", _torso_p(Vector3(0.23, -0.20, -0.06)))
	_mark(pts, "pack_center", _torso_p(Vector3(0.0, 0.02, -0.18)))
	_mark(pts, "pack_top", _torso_p(Vector3(0.0, 0.20, -0.18)))
	_mark(pts, "pack_bottom", _torso_p(Vector3(0.0, -0.15, -0.18)))
	_mark(pts, "roll_l", _torso_p(Vector3(-0.19, 0.22, -0.17)))
	_mark(pts, "roll_r", _torso_p(Vector3(0.19, 0.22, -0.17)))
	# reference carrying positions (2D painter may use these for port arms)
	_mark(pts, "port_butt", _torso_p(Vector3(-0.12, -0.20, 0.20)))
	_mark(pts, "port_muzzle", _torso_p(Vector3(0.16, 0.55, 0.12)))
	_mark(pts, "port_hand_r", _torso_p(Vector3(-0.10, -0.12, 0.22)))
	_mark(pts, "port_hand_l", _torso_p(Vector3(0.10, 0.23, 0.20)))
	return pts

func _export_markers() -> void:
	var data: Dictionary = {}
	for anim in ANIMS.keys():
		for d in range(8):
			_root.rotation.y = YAWS[d]
			for i in range(int(ANIMS[anim])):
				_set_pose(anim, i)
				await get_tree().process_frame
				data["%s|%d|%d" % [anim, d, i]] = {
					"yaw": YAWS[d],
					"points": _collect_markers(),
				}
		print("exported ", anim)
	var f := FileAccess.open(OUT_DIR + "/markers.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(data))
	f.close()
	print("markers saved")
