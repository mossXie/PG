# 胶片颗粒（Film Grain）

Darkwood 风格的胶片颗粒后处理。**只在游戏世界内生效**：
`FilmGrain` 实例放在 `modules/world/world.tscn` 中，`CanvasLayer.layer = 10`，
高于世界画面与视野后处理、低于游戏 HUD（`TimeControl` 第 20 层）和暂停菜单（`PauseMenu` 第 30 层）。
主菜单、设置界面、存档选择等独立场景没有该节点，因此不会出现颗粒；
游戏内暂停菜单/时间 HUD 的按钮与文字位于颗粒层之上，不会被颗粒覆盖。

## 文件

- `film_grain.tscn`：根节点 `FilmGrain`（CanvasLayer，layer 10）+ 全屏 `GrainOverlay`（ColorRect，鼠标穿透）。
  在 `world.tscn` 中以 `FrontlineOutpost` 同等的地图子节点方式实例化（不是 Autoload）。
- `film_grain.gdshader`：`hint_screen_texture` 读取下层已渲染画面，叠加三层（1×、1.5×、2.5×）黑白噪声；
  颗粒以 24fps 刷新，暗部/中间调权重 1.0，高光降到 0.45；不改色调、不压暗画面。
- `film_grain.gd`：`_ready` 时读取 `SettingsManager.film_grain_enabled`，并监听 `settings_changed`，
  实时切换 `GrainOverlay.visible`。

## 设置

- `SettingsManager` 新增 `film_grain_enabled: bool`，默认 `true`；
- 入口：`SettingsManager.set_film_grain(enabled)`；
- 持久化：`user://settings.cfg` 的 `[display] film_grain=true/false`；
- 设置界面“胶片颗粒”行（开/关）即时保存并触发叠加层显隐；“恢复默认设置”会恢复为开；
- 在设置页切换时粒子的预览不会出现（设置页本身不属于游戏世界），返回游戏后立即按新设置生效；
- 重启后 `SettingsManager` 先加载配置，进入世界时 `FilmGrain` 读取状态，因此开关状态跨重启保留。

## 调参

颗粒强度/帧率/颗粒尺寸在 `film_grain.tscn` 的 `FilmGrainMat` 材质上：

- `grain_intensity`（默认 `0.085`）：0 关闭，0.16 已非常重；推荐 0.06–0.10 区间微调；
- `grain_fps`（默认 `24`）：颗粒刷新帧率；
- `grain_size`（默认 `1.0`）：颗粒基础像素大小。

## 层级约定

| 层 | 节点 | 说明 |
| ---: | --- | --- |
| 世界默认层 | `World` 下地图/玩家/`VisionFilter` | 被颗粒读取 |
| 10 | `World/FilmGrain` | 只在这一层叠加颗粒 |
| 20 | `World/TimeControl`（HUD） | 在颗粒之上 |
| 30 | `World/PauseMenu` | 在颗粒之上 |

因此暂停时世界画面仍通过半透明遮罩显示颗粒，但暂停菜单与 HUD 文字保持清晰。
若以后希望把颗粒移到 HUD 之上，只需调整 `FilmGrain` 或对应的 CanvasLayer 层号；
若希望覆盖主菜单，则需要在主菜单场景另放一个 FilmGrain 实例（当前不需要）。
