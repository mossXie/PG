"""Generate the first-round pixel style sample note as a Word document."""
from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

WS = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫")
PROJECT = Path(r"F:\神罚瘟疫\visual_check\pixel_style_sample")
DELIV = WS / "交付_像素风样张"
DELIV.mkdir(parents=True, exist_ok=True)
NAME = "像素风样张说明（第一轮）.docx"


def font(run, size=None, bold=None, color=None):
    run.font.name = "Microsoft YaHei"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*[int(round(v * 255)) for v in color])


def p(doc, text, size=10.5, bold=False, color=(0.16, 0.13, 0.10), style=None, italic=False):
    par = doc.add_paragraph(style=style)
    r = par.add_run(text)
    font(r, size=size, bold=bold, color=color)
    r.italic = italic
    return par


def caption(doc, text):
    return p(doc, text, size=9.5, color=(0.38, 0.34, 0.28), italic=True)


def bullet(doc, text, size=10):
    par = doc.add_paragraph(style="List Bullet")
    r = par.add_run(text)
    font(r, size=size, color=(0.16, 0.13, 0.10))
    return par


def add_footer(doc):
    par = doc.sections[0].footer.paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = par.add_run("神罚瘟疫 · 像素风样张说明（第一轮）  ")
    font(r, size=8.5, color=(0.45, 0.42, 0.38))
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "1"
    run.append(t)
    fld.append(run)
    par._p.append(fld)


def image(doc, file: str, width_cm=16.5):
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = par.add_run()
    run.add_picture(str(PROJECT / file), width=Cm(width_cm))
    return par


def main():
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    style.font.size = Pt(10.5)
    style.paragraph_format.line_spacing = 1.35
    style.paragraph_format.space_after = Pt(5)
    for sname, size, color in (
        ("Heading 1", 14.5, (0.20, 0.17, 0.13)),
        ("Heading 2", 12, (0.25, 0.21, 0.16)),
        ("Title", 22, (0.14, 0.12, 0.09)),
    ):
        s = doc.styles[sname]
        s.font.name = "Microsoft YaHei"
        s._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        s.font.size = Pt(size)
        s.font.bold = True
        s.font.color.rgb = RGBColor(*[int(round(v * 255)) for v in color])
    sec = doc.sections[0]
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    add_footer(doc)

    doc.add_paragraph("像素风样张说明（第一轮）", style="Title")
    p(doc, "《神罚瘟疫：莱比锡灾变前线》 · 2026-12-20 · Godot 4.8", size=10.5,
      color=(0.38, 0.34, 0.28)).alignment = WD_ALIGN_PARAGRAPH.CENTER
    p(doc, "范围：先做一小块像素样张看风格；保留当前 3/4 视角与 Darkwood 视野；玩法不变，只换美术。",
      size=10, color=(0.38, 0.34, 0.28), bold=True).alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading("一、本轮做了什么", level=1)
    p(doc, "参考图是明亮的正俯视像素战地（草地、石砌星形要塞、绿林、小兵方阵）。按你选择的方向，这次没有把游戏改成俯视战场，"
           "也没有动玩法；只在现有的 3/4 视角和 Darkwood 视野框架里，制作了一批原创像素风样张素材：", size=10)
    bullet(doc, "新绘草地、泥路与林缘地表；新绘像素阔叶林、灌木、石块（样张场景内约 30 余棵树、20 余丛灌木与 6 块石头）。")
    bullet(doc, "新绘一座 3/4 视角石砌星形工事，以及一栋木骨架农舍；两者均为样张绘制，不使用参考图里的游戏素材。")
    bullet(doc, "玩家八视图：由现有高清八方向表降采样为 32×48 艺术像素（每 6 个图像像素一块），保留朝向映射和当前约 66 像素的世界显示高度。")
    bullet(doc, "把上述素材拼成一张样本场景，并在真实 Godot 世界场景里验证了当前 3/4 镜头与视野后处理；临时验证场景已删除，主场景已还原。")
    p(doc, "参考图与当前项目是两套不同的美术体系：参考图是正俯视、小单位、明亮无遮挡的像素风格；当前项目是 3/4 斜俯视、Darkwood 视野压暗、单角色生存。"
           "本样张选择的是“把贴图语言换成明亮像素风”，保留原有视角、视野与玩法。", size=9.5, color=(0.35, 0.31, 0.26))

    doc.add_heading("二、样张图像", level=1)
    doc.add_heading("1. 风格合成板（先看整体语言）", level=2)
    image(doc, "pixel_style_comp.png")
    caption(doc, "图 1　风格合成板：草地/土路、绿林、星形工事、农舍与玩家像素八视图。为看全场景，画幅比游戏默认 0.70× 镜头更宽；"
                "这是风格样张，不是最终地图。")

    doc.add_heading("2. 当前游戏镜头里的实际贴图测试", level=2)
    image(doc, "pixel_style_ingame_raw.png")
    caption(doc, "图 2　真实 Godot 世界场景（临时换入样张地图），保留当前 0.70× 3/4 镜头；关闭 Darkwood 视野并隐藏 HUD/胶片颗粒，仅用于看贴图。")
    image(doc, "pixel_style_ingame_vision.png")
    caption(doc, "图 3　同一镜头，打开当前 Darkwood 视野（面向石砌工事）。这是保留当前视野系统后的真实效果：锥内彩色，锥外压暗/低饱和；"
                "若要与参考图那样全画面明亮，需要另行决定是否弱化或关闭视野压暗。")

    doc.add_heading("3. 玩家八视图样张", level=2)
    image(doc, "pixel_style_player_8view.png")
    caption(doc, "图 4　像素玩家八视图。此轮是降采样占位，颜色偏写实；若确定改用像素风，正式版会按同一像素密度重绘 idle/walk/run/crouch 的整套八方向动作，"
                "而不是直接拿缩图上线。")

    doc.add_heading("4. 环境素材板", level=2)
    image(doc, "pixel_style_assets_board.png")
    caption(doc, "图 5　环境素材与主色板。用于确认“草地/林地/泥土/石材/屋顶/人物”六组颜色和像素密度。")

    doc.add_heading("三、限制与需要知道的事", level=1)
    bullet(doc, "参考图是他人游戏画面，样张没有抠取或复用其像素；除玩家图由项目现有高清图降采样外，其余地形、树木、工事、农舍均为本轮新绘。")
    bullet(doc, "查看图 2、图 3 时，UI/HUD 与胶片颗粒被暂时隐藏；本轮只验证贴图语言，没有改 UI 字体/按钮/面板。正式换肤时 UI 是否像素化需要单独决定。")
    bullet(doc, "当前游戏的逻辑分辨率是 1152×648（窗口设为 1920×1080 时由引擎拉伸），相机默认 0.70×；这会让画面呈现“近景单角色”规模，"
                "与参考图那种俯瞰大场面不同。风格合成板为看清素材使用了更宽的构图；若你想要参考图的视野规模，需要调整相机默认缩放/美术比例——这会改变镜头观感，"
                "与你这次选择的“保留 3/4 视角”不冲突但属于额外一项。")
    bullet(doc, "现有 8 类建筑、约 59 件道具、背景树/枯树/岩石、玩家四套八向动作都要逐个重绘或转换，工作量远超一张样张；本轮没有改正式地图和正式美术文件。")
    bullet(doc, "像素素材若要长期使用，建议统一改为最近邻过滤（nearest），并确定 16/24/32 像素的瓦片与角色密度；"
                "当前样张环境约 2 世界像素=1 艺术像素，玩家因沿用现有帧尺寸略高一些（约 1.6），正式版可据此统一。")

    doc.add_heading("四、如果这个方向通过，下一步", level=1)
    p(doc, "建议先做一个可玩的垂直切片，而不是一口气替换全部贴图：选当前前哨地图的一小块（含 1 栋建筑、1 片林地、1 条路和玩家 idle/walk），"
           "把样张密度做成正式资产，确认在正常 0.70× 镜头和当前视野下耐看、帧率稳定，再批量铺开。", size=10)
    bullet(doc, "环境：重绘 8 类建筑、约 59 件道具、背景树、枯树、岩石、地表瓦片和雾/光等效果。")
    bullet(doc, "玩家：四套动作 × 八方向按选定像素密度重绘；同时决定是否保留 8 方向与现在约 66px 的世界高度。")
    bullet(doc, "系统：切换贴图过滤、整理素材目录、清理旧高清图引用；保留当前 L1-2 移动与视野参数。")
    bullet(doc, "UI（可选）：如果也要像素风，需重做 HUD/时钟/菜单字体与边框，而不是只换场景贴图。")

    doc.add_heading("五、需要你拍板的三件事", level=1)
    bullet(doc, "这个明亮像素风 + 当前 3/4 视角/视野的方向，是否继续？若继续，是全量置换，还是先做上述垂直切片？")
    bullet(doc, "玩家像素角色：接受现在这种从高清图降采样的密度/色调，还是希望正式版重绘得更鲜艳、更接近参考图的小兵感？")
    bullet(doc, "镜头规模：保留现在 0.70× 的近景，还是把默认缩放调小（例如视角更宽），以更接近参考图的大场景？注意后者会改变当前前哨地图的构图。")
    p(doc, "样张文件：visual_check/pixel_style_sample/；素材 PNG 与生成脚本在本交付目录及其 assets/tools 子目录。",
      size=9, color=(0.4, 0.36, 0.3))

    out = DELIV / NAME
    doc.save(str(out))
    # copy images and sample raw assets used for review
    for f in [
        "pixel_style_comp.png", "pixel_style_ingame_raw.png", "pixel_style_ingame_vision.png",
        "pixel_style_player_8view.png", "pixel_style_assets_board.png",
        "sample_map_art.png", "player_idle_pixel_8view.png",
    ]:
        shutil.copy2(PROJECT / f, DELIV / f)
    # tools and reusable assets
    tools_src = WS / "art_pipeline" / "pixel_style"
    tools_dst = DELIV / "tools"
    tools_dst.mkdir(exist_ok=True)
    for f in tools_src.glob("*.py"):
        shutil.copy2(f, tools_dst / f.name)
    assets_dst = DELIV / "assets"
    assets_dst.mkdir(exist_ok=True)
    for f in (PROJECT / "assets").iterdir():
        if f.is_file():
            shutil.copy2(f, assets_dst / f.name)
    print("doc saved:", out)


if __name__ == "__main__":
    main()
