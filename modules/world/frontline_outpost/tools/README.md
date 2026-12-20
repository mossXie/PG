# 前线前哨离线美术与场景生成工具

这些 Python 脚本只用于**离线**重绘贴图、重建道具场景和地图 `.tscn`；游戏运行时不会加载它们。
所需 Python 包：`numpy`、`Pillow`；`source_textures/` 内已放入所需的 12 张 ambientCG CC0 Color 贴图。

## 管线顺序

```text
gen_terrain.py   # 地面、地形叠加层、外围森林过渡、弹坑/焦土/积水/瓦砾、薄雾、光照与粒子贴图
gen_nature.py    # 枯树、灌木、岩石、倒木、树桩、草丛
gen_props.py     # 营地与工事道具
gen_buildings.py # 8 栋建筑（最耗时，约 2 分钟）
build_scenes.py  # 根据 *_meta.json 生成 59 个可复用道具场景 .tscn
build_map.py     # 生成 frontline_outpost.tscn（地面、贴花、薄雾、森林、全部道具实例）
```

可以只重建某一类，例如 `python gen_buildings.py forge_shed chapel_ruin` 或
`python gen_nature.py rock_a rock_b`；脚本会把结果合并写回对应的 `*_meta.json`。
完整重建请严格按上面的顺序执行，否则 `build_scenes.py` / `build_map.py` 会用到旧的尺寸、灯位等元数据。

## 路径与输出

- 贴图与场景输出到 `modules/world/frontline_outpost/`；预览图与拼版输出到
  `visual_check/frontline_outpost/`。
- 脚本按 `__file__` 相对定位项目根目录；`dw_art.py` 的 `load_cc0()` 优先读取
  `tools/source_textures/`。个别字体使用 Windows 系统字体（`C:\Windows\Fonts\arialbd.ttf`），
  缺字体时会退回 Pillow 默认字体。
- 重新生成会覆盖同名 PNG / `.tscn` / meta JSON。若已在 Godot 编辑器里手动调整过场景，
  重跑 `build_scenes.py` 或 `build_map.py` 会把那些手动改动覆盖掉；此时应改为直接编辑 `.tscn`。

## 视觉验收脚本

`verify/` 保存了开发期使用的 Godot 自动截图与运行时冒烟测试脚本（`visual_check.*`、
`smoke_test.*`、`occluder_diag.*` 的存档版本）。它们**不在**正式项目内；需要时复制回
`res://tools/`，把 `project.godot` 的 `run/main_scene` 临时改为对应 `.tscn`，
以 1280×720 窗口运行并截图/打印测试结果，验证后务必改回 `res://modules/main_menu/main_menu.tscn`。
其中 `visual_check.gd` 的截图输出目录是开发机上的工作区绝对路径，换机器使用时需改 `OUT_DIR`。

