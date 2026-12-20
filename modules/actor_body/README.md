# 玩家身体与八方向精灵

`actor_body.gd` 是玩家/NPC 共用的 2D 身体模型：脚底锚点在节点原点，提供 6 个命中部位
（头、躯干、左/右臂、左/右腿），显示可用 8 方向手绘序列帧。帧格式为 **192×288**，
每张表 **8 行 × 若干列**；8 行按屏幕角度从右开始顺时针排列：

| 行 | 角度（`facing_angle`） | 画面朝向 | 本次八视图参考图编号 |
| ---: | ---: | --- | ---: |
| 0 | 0° | 右 | 3（RIGHT） |
| 1 | 45° | 右下 / 前右 | 2（FRONT-RIGHT） |
| 2 | 90° | 下 / 正面 | 1（FRONT） |
| 3 | 135° | 左下 / 前左 | 8（FRONT-LEFT） |
| 4 | 180° | 左 | 7（LEFT） |
| 5 | 225° | 左上 / 后左 | 6（REAR-LEFT） |
| 6 | 270° | 上 / 背面 | 5（REAR） |
| 7 | 315° | 右上 / 后右 | 4（REAR-RIGHT） |

## 玩家当前使用的像素精灵表

| 动画 | 文件 | 帧数 × 方向 | 说明 |
| --- | --- | ---: | --- |
| idle 待机 | `assets/line_infantry2d_idle_pixel.png` | 6 × 8 | 由对应 `*_hq` 整帧降采样为 32×48 艺术像素，再最近邻放回 192×288 帧 |
| walk 行走 | `assets/line_infantry2d_walk_pixel.png` | 12 × 8 | 同上；直接继承原八方向动作的帧布局与节奏 |
| run 奔跑 | `assets/line_infantry2d_run_pixel.png` | 12 × 8 | 同上；步幅与身体起伏沿用原动画 |
| crouch 蹲伏 | `assets/line_infantry2d_crouch_pixel.png` | 8 × 8 | 同上；姿态与脚底锚点沿用原动画 |

`player.tscn` 的 `idle_sheet` / `walk_sheet` / `run_sheet` / `crouch_sheet` 现在指向四个 `*_pixel.png` 文件，
`ActorBody.sprite_texture_filter` 设为 `1`（最近邻）。旧四套 `*_hq.png` 仍保留在 assets 中，可随时回退；
**除玩家外，地图、建筑、植被、道具、视野贴图均未改动**。像素表采用与环境不同的密度也不影响碰撞、命中区或移动逻辑。

## 锚点与显示

- 帧尺寸 192×288、脚底像素 `sprite_feet_pixel_y = 259`、`sprite_pixel_scale = 0.35042735`、
  `player.tscn` 中 ActorBody 缩放 0.75，与旧表完全一致，未改碰撞或命中区。
- 新八视图公共缩放：`0.433735`（以最高视图 581px 为基准缩到 252px 内容高度），脚底对齐到第 259 像素行，
  以靴底中心对准帧中心 96px。idle 帧高约 249–255px，walk/run 为 249–256px，crouch 约 220–223px；
  walk/run/crouch 所有帧均检查过未触边裁切。
- `ActorBody.sprite_texture_filter` 为导出项（默认 1 = 最近邻）；`player.tscn` 现在也使用 1，
  以保持像素表边缘锐利；若要回退高清表，可改回 2 = LINEAR。

## 转向平滑动画

`ActorBody` 新增了朝向过渡，不再在 45° 档位处硬切：

- `direction_blend_time`（默认 `0.16s`）：切换朝向时把旧朝向 Sprite2D 作为残影盖在新朝向之上，线性淡出；
- `direction_step_time`（默认 `0.04s`）：目标朝向与当前朝向相差多档（如 0°→90°）时，每 0.04s 走一档，
  依次经过右下、下等中间朝向；正好 180° 时固定沿正向（右→右下→下…）转；
- 最多同时保留 6 个残影，快速连续转动时自动丢弃最接近淡完的旧残影；
- 3° 迟滞（`DIRECTION_HYSTERESIS`）：防止鼠标停在 22.5°/67.5° 等分界附近时来回抖动；
- 残影排在主立绘上方、旧残影之下，逐帧衰减；`direction_blend_time = 0` 可完全关闭过渡恢复硬切。
- 这些参数都在 `ActorBody` 的导出属性里，可在编辑器中调整；实际玩家运行时由 `player.gd` 每物理帧以
  `facing_angle` 调用 `set_visual_direction()`，朝向动画与视野锥角度互不干扰（视野仍即时跟随鼠标）。

## 参考图与离线处理

- 原图：`tools/player_8view/reference_8view.jpg`（用户提供，1344×756，8 个视图 + 标签）。
- 抠图：使用 BiRefNet_lite ONNX（onnxruntime CPU，输入 1024×1024，按正方形补边保持比例）得到 8 个
  alpha 蒙版；再用连通域取主体、清理相邻视图碎块、补洞、保留软边。
- 清理后的原始分辨率整身图：`tools/player_8view/clean/fig1.png` … `fig8.png`
  （编号 1–8 对应参考图从左到右：FRONT、FRONT-RIGHT、RIGHT、REAR-RIGHT、REAR、REAR-LEFT、LEFT、FRONT-LEFT）。
- 组装脚本：`tools/player_8view/extract_player_figures.py`（抠图）与
  `tools/player_8view/build_player_8view.py`（初版 idle 排版）、
  `tools/player_8view/build_player_animations.py`（当前四套 `*_hq` 动画图的完整生成器）。
  玩家像素表由 `tools/player_8view/make_player_pixel_sheets.py` 从高清表生成，
  预览在 `visual_check/player_8view/pixel_sheets/`。
  脚本中的路径为开发机绝对路径，重新运行时需要改成本机路径；
  抠图依赖 `onnxruntime`、`opencv-python-headless`、`Pillow`、`numpy`，
  动画生成依赖 `opencv-python-headless`、`Pillow`、`numpy`，
  模型文件 `birefnet_lite.onnx` 未随项目携带。
- 动画生成方式：把每个视图拆成 `body`（头/躯干/手臂/装备）和若干 `legs` 图层；`legs` 绕各腿顶部枢轴
  摆动并在抬腿相位缩短，`body` 做上下起伏与前倾；侧视图只有一个可见腿图层，动画时叠加一个压暗的
  后腿副本。crouch 另外整体压低上身并缩身，最后按统一脚底锚点缩放到 192×288 帧。
- 预览：`visual_check/player_8view/`（参考顺序八视图、引擎行顺序八视图）、
  `visual_check/player_8view/animations/`（walk/run/crouch/idle 八方向实机、动作循环、转向过渡）。

## 已知限制

- 参考图是静态站姿，走/跑/蹲是用 2D 切分傀儡（腿摆动 + 身体起伏/前倾）生成的，不是逐帧重新手绘；
  手臂、枪和装备随躯干一起移动，没有独立摆臂。在高倍镜头下可能看到个别切分处的简化处理。
- crouch 是通过下身枢轴摆动 + 降低上身 + 整体纵向收身表现的蹲姿，不是完全重绘的屈膝骨架。
- 若后续需要更精细的动作（例如摆臂、持枪姿态变化），可以在 `body`/`legs` 基础上继续分层或逐帧重绘。
- 高清表是平滑手绘风；当前玩家实际使用像素表，高清表保留作回退，环境贴图不受影响。
  默认 1280×720 下角色显示高度保持不变（约 66 世界像素）。
