# 靶场地图（Target Range）

主菜单“靶场”进入。场景 `target_range.tscn` 复用 Player/HUD/PauseMenu/TimeControl/VisionFilter/FilmGrain，并加载专用 `RangeMap`。

- 尺寸：5400×2600 世界像素（约 112.5×54 视觉米），静态地面绘制在 visibility_layer=2，供 StaticEnvCapture 捕获。
- 玩家射击线：x=900、y=1200；靶位在 y=1200，距离 x 增量按 48px/米：
  - 10m → 1380
  - 20m → 1860
  - 34m → 2532（W01 压缩后的有效射程）
  - 50m → 3300
  - 80m → 4740（接近 85m 最大射程）
- 敌军标记靶：x=1476、y=1450，距玩家约 13.1m；加入 `enemy` 组，绘制红色靶圈/标旗，位于独立红色区域，不与练习靶重叠。
- 进入时 `target_range.gd` 会重置 BodyManager/InventoryManager/TimeManager 到正午并发放 C07、C19、C34、C30 与额外 D05（不写入存档、无获得提示）。
- 测试：`modules/combat/tools/combat_visual_check.tscn` 使用本场景，校验靶位、敌军标记距离/分组、不重叠、右键瞄准/视锥/镜头/80m 距离/装填/恐慌/冷兵器模式，并产出 `visual_check/combat/` 截图。
