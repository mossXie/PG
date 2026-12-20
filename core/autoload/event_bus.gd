extends Node

## 事件总线：集中定义跨系统的全局信号，系统间通过它松耦合通信。
## 只放真正跨多个系统的信号；各 Manager 内部状态信号仍放各自脚本中。

## 跨天信号：day 为新的游戏天序号
signal day_changed(day: int)

## 睡眠状态变化：is_sleeping=true 入睡，false 醒来
signal sleep_state_changed(is_sleeping: bool)

## HUD 消息流：任意系统发出临时提示；kind 为 info / warning / danger / success
signal hud_message(text: String, kind: String)
