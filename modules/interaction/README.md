# 场景交互模块（L2 第一阶段）

把“靠近—提示—按键/长按—交互”做成独立模块，第一版接入地面拾取物和前哨水井。

## 文件

| 文件 | 职责 |
| --- | --- |
| `interaction_manager.gd` | 挂在世界场景的 `InteractionManager` 节点。每 0.08s 在 `interactable` 组中找玩家附近最近的可用目标，处理目标高亮、即时按 `interact` 与长按进度；`item_dropped` 时在玩家附近生成拾取物。 |
| `pickup_item.gd/.tscn` | 地面物品。手绘袋状图标（程序绘制，无贴图依赖），加入 `interactable` 组，`visibility_layer=4`（动态层，视锥外隐藏）。 |
| `pickup_spawner.gd` | 在前哨庭院/水井附近放置 6 处初始补给（面包、纸包弹、绷带、硬饼干、葡萄酒、软麻布）。 |
| `water_source.gd` | 水井交互点：水壶未满时长按打水，水壶已满/没有水壶时给出提示。 |

## 新增可交互物

节点加入 `interactable` 组（或挂在场景中），实现以下方法：

- `is_available(player) -> bool`：是否参与目标选择。
- `get_interaction_prompt(player) -> String`：提示文本（包含当前按键文本，读取 `SettingsManager.get_bind_text("interact")`）。
- `get_hold_time() -> float`：0 表示按一下即可；大于 0 表示需要按住该秒数。
- `interact(player) -> void`：执行交互。
- 可选 `set_highlighted(bool)` 用于目标高亮。

`InteractionManager` 依赖玩家在 `player` 组中（`player.gd` 在 `_ready` 加入），HUD 通过 `get_prompt_text()`、`get_hold_time()`、`get_hold_progress()` 读取提示与进度条。

## 按键

- 默认交互 / 拾取：E（`SettingsManager` 的 `interact` 动作，可在 设置 → 控制 改绑）。
- 提示文本和长按进度条由 HUD 底部中央显示。
- 长按按现实秒计算（水井默认 1.2 秒）；松开即重置进度。

## 拾取物数据

`PickupItem.setup(item_id, count, meta)`；`meta` 支持 `portions`（水壶剩余水量）、`freshness_seconds`、`durability`。拾取调用 `InventoryManager.add_item`，成功后才减少并提示。丢弃的物体会通过同一拾取物场景生成。

## 当前边界

- 这是“散落拾取物”，不是可搜索容器；容器、容器库存与搜刮产出属于 L2-3。
- 当前拾取物只有程序绘制的小袋图标，尚无每件物品独立图标；等物品美术接入后替换。
- 水井只提供水壶打水，不含“直饮天然水/煮沸”等 L2-M1 水质分支。
