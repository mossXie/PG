# 字体说明

- 默认 UI 字体：`FusionPixel12_SC.ttf`（Fusion Pixel 12px Proportional zh_hans，12 像素中文字体），由 `PixelFont.tres` 封装。
- 来源与许可：TakWolf / fusion-pixel-font，SIL Open Font License 1.1；本文件取自 npm 包 `@fontpkg/fusion-pixel@20220405.0.0` 内的 `fusion-pixel.ttf`。许可证全文见 `OFL-FusionPixel.txt`。
- 回退字体：`NotoSansSC.ttf`（思源黑体，用于像素字体缺失字符），在 `PixelFont.tres` 的 `fallbacks` 中挂接。
- 导入参数：`FusionPixel12_SC.ttf.import` 已设 `antialiasing=0`、`hinting=0`、`subpixel_positioning=0`、`generate_mipmaps=false`，避免像素字形被平滑或亚像素采样。
- 生效位置：`project.godot` 的 `gui/theme/custom_font` 指向 `PixelFont.tres`；`core/themes/menu_theme.tres` 的 `default_font` 同样指向 `PixelFont.tres`；`ButtonFont.tres` / `BoldFont.tres` 改为引用该像素字体。
- 中文字号按 12px 基准取用；HUD 小字 12–14，面板 14–16，标题 18–32。
