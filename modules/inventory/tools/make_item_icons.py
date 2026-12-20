# -*- coding: utf-8 -*-
"""
生成简易像素物品贴图并写入 items.json 的 icon 字段。
规则：同类型共用一个 16×16 像素图标（如全枪械共用 firearm、面包共用 bread）。
输出：
  F:/神罚瘟疫/assets/ui/items/<icon>.png
  F:/神罚瘟疫/assets/data/items.json （新增 icon 字段）
  C:/Users/Administrator/Desktop/神罚瘟疫/交付_物品像素图标/物品图标总览.png（联系表）
"""
import json
import os
import sys
from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8")

ITEMS_JSON = r"F:\神罚瘟疫\assets\data\items.json"
ICON_DIR = r"F:\神罚瘟疫\assets\ui\items"
CONTACT = r"C:\Users\Administrator\Desktop\神罚瘟疫\交付_物品像素图标\物品图标总览.png"

# 调色板
O = (24, 19, 14, 255)      # 描边
K = (48, 36, 25, 255)      # 深棕
B = (112, 78, 46, 255)     # 木棕
T = (166, 128, 78, 255)    # 浅棕
C = (222, 201, 158, 255)   # 米白
W = (238, 232, 215, 255)   # 白
S = (156, 166, 172, 255)   # 亮钢
D = (80, 92, 100, 255)     # 暗钢
R = (142, 44, 40, 255)     # 红
G = (44, 64, 88, 255)      # 蓝
N = (76, 104, 58, 255)     # 绿
Y = (204, 162, 68, 255)    # 金
M = (126, 92, 53, 255)     # 皮革
A = (112, 108, 98, 255)    # 石
P = (92, 58, 92, 255)      # 紫
E = (56, 48, 38, 255)      # 深色底

def canvas():
    return Image.new("RGBA", (16, 16), (0, 0, 0, 0))

def rect(d, box, c, outline=None):
    d.rectangle(box, fill=c, outline=outline)

def ell(d, box, c, outline=None):
    d.ellipse(box, fill=c, outline=outline)

def poly(d, pts, c, outline=None):
    d.polygon(pts, fill=c, outline=outline)

def line(d, pts, c, width=1):
    d.line(pts, fill=c, width=width)

# -------------------- 食品 --------------------
def i_bread(d):
    ell(d, (2, 4, 13, 12), T, O)
    ell(d, (3, 5, 12, 9), (194, 154, 98, 255))
    line(d, [(5, 6), (6, 10)], K)
    line(d, [(8, 5), (9, 10)], K)
    line(d, [(11, 6), (12, 9)], K)
    d.point((4, 11), fill=K); d.point((12, 10), fill=K)

def i_sack(d):
    poly(d, [(4, 4), (11, 4), (13, 8), (12, 13), (4, 13), (2, 8)], T, O)
    rect(d, (5, 2, 10, 5), B, O)
    line(d, [(5, 5), (10, 5)], K)
    line(d, [(5, 8), (11, 8)], K)
    rect(d, (6, 9, 10, 10), (190, 160, 110, 255))

def i_produce(d):
    ell(d, (3, 4, 12, 13), N, O)
    ell(d, (4, 4, 8, 8), (116, 146, 76, 255))
    line(d, [(8, 2), (8, 4)], K)
    ell(d, (9, 2, 12, 5), N, O)
    d.point((10, 5), fill=O)

def i_meat(d):
    ell(d, (2, 4, 13, 12), R, O)
    ell(d, (4, 5, 10, 10), (190, 92, 78, 255))
    rect(d, (11, 8, 14, 11), W, O)
    line(d, [(5, 6), (8, 6)], (230, 160, 140, 255))
    line(d, [(5, 9), (9, 9)], (120, 40, 36, 255))

def i_fish(d):
    ell(d, (1, 5, 10, 11), S, O)
    poly(d, [(9, 8), (14, 4), (14, 12)], D, O)
    d.point((4, 7), fill=O)
    line(d, [(5, 9), (8, 9)], D)
    line(d, [(2, 5), (6, 5)], W)

def i_egg(d):
    ell(d, (4, 2, 11, 13), C, O)
    ell(d, (5, 3, 8, 6), W)
    line(d, [(5, 11), (9, 12)], T)

def i_cheese(d):
    poly(d, [(2, 9), (8, 4), (13, 6), (13, 12), (2, 12)], Y, O)
    poly(d, [(2, 9), (8, 4), (8, 9)], (230, 196, 104, 255), O)
    ell(d, (5, 8, 7, 10), K)
    ell(d, (9, 9, 11, 11), K)
    line(d, [(7, 12), (12, 12)], (150, 112, 40, 255))

def i_bottle(d):
    rect(d, (5, 5, 10, 13), G, O)
    rect(d, (6, 2, 9, 5), G, O)
    rect(d, (6, 1, 9, 2), B, O)
    rect(d, (6, 6, 9, 9), (70, 92, 118, 255))
    line(d, [(7, 10), (9, 12)], W)
    line(d, [(7, 7), (7, 8)], (150, 180, 200, 255))

def i_cup(d):
    poly(d, [(3, 6), (11, 6), (10, 13), (4, 13)], C, O)
    ell(d, (3, 4, 11, 8), C, O)
    ell(d, (4, 5, 10, 7), (110, 74, 42, 255))
    ell(d, (9, 7, 14, 12), (0, 0, 0, 0), O)
    line(d, [(6, 2), (6, 4)], S)
    line(d, [(9, 2), (9, 4)], S)

def i_bowl(d):
    ell(d, (1, 5, 14, 13), B, O)
    ell(d, (2, 4, 13, 8), C, O)
    ell(d, (4, 5, 11, 7), (190, 130, 60, 255))
    line(d, [(4, 11), (11, 11)], K)
    d.point((7, 9), fill=N)

def i_jar(d):
    rect(d, (3, 5, 12, 13), (132, 108, 72, 255), O)
    ell(d, (5, 3, 10, 6), (120, 100, 68, 255), O)
    rect(d, (4, 6, 11, 11), (218, 168, 70, 255))
    line(d, [(4, 7), (4, 11)], W)
    line(d, [(6, 12), (10, 12)], (90, 70, 40, 255))

def i_canteen(d):
    ell(d, (3, 4, 12, 13), B, O)
    ell(d, (4, 5, 11, 11), T)
    rect(d, (6, 1, 9, 4), D, O)
    line(d, [(3, 6), (1, 8)], K)
    d.point((7, 8), fill=O)

# -------------------- 武器 --------------------
def i_firearm(d):
    # 斜放滑膛枪：枪托-机匣-枪管
    line(d, [(2, 13), (11, 4)], B, 2)
    line(d, [(3, 12), (11, 4)], T, 1)
    line(d, [(10, 5), (15, 1)], S, 2)
    line(d, [(11, 4), (15, 1)], D, 1)
    line(d, [(5, 9), (7, 11)], K, 1)
    d.point((6, 9), fill=O)
    line(d, [(4, 13), (6, 13)], K)

def i_blade(d):
    line(d, [(2, 14), (12, 4)], S, 2)
    line(d, [(12, 4), (15, 1)], W, 1)
    line(d, [(1, 12), (4, 15)], B, 2)
    line(d, [(3, 13), (13, 3)], S)
    d.point((13, 2), fill=W)

def i_axe(d):
    line(d, [(4, 14), (10, 5)], B, 2)
    line(d, [(5, 13), (10, 6)], T, 1)
    poly(d, [(8, 3), (14, 2), (13, 8), (9, 7)], S, O)
    line(d, [(10, 4), (12, 4)], W)
    line(d, [(3, 14), (5, 14)], K)

def i_lance(d):
    line(d, [(2, 14), (13, 3)], B, 2)
    line(d, [(3, 13), (13, 3)], T, 1)
    poly(d, [(12, 3), (15, 0), (14, 5)], S, O)
    poly(d, [(9, 5), (12, 4), (10, 8)], R, O)

def i_club(d):
    line(d, [(3, 14), (9, 6)], B, 3)
    ell(d, (8, 2, 14, 8), T, O)
    line(d, [(10, 4), (12, 6)], K)
    line(d, [(4, 13), (5, 14)], K)

def i_cannon(d):
    line(d, [(2, 12), (13, 12)], B, 2)
    line(d, [(4, 10), (12, 7)], D, 3)
    line(d, [(6, 9), (12, 7)], S, 1)
    ell(d, (2, 9, 8, 15), B, O)
    ell(d, (4, 11, 6, 13), K)
    line(d, [(12, 7), (14, 5)], S)

def i_shell(d):
    ell(d, (3, 4, 13, 14), D, O)
    ell(d, (5, 6, 10, 11), S)
    line(d, [(8, 1), (8, 4)], B, 2)
    d.point((9, 1), fill=Y)
    d.point((10, 2), fill=(230, 180, 80, 255))
    line(d, [(4, 13), (12, 13)], (40, 40, 38, 255))

def i_wagon(d):
    rect(d, (2, 4, 12, 10), B, O)
    rect(d, (3, 3, 11, 5), T)
    ell(d, (1, 9, 6, 14), K, O)
    ell(d, (9, 9, 14, 14), K, O)
    ell(d, (3, 11, 4, 12), T)
    ell(d, (11, 11, 12, 12), T)
    line(d, [(12, 5), (15, 3)], B, 2)

def i_cartridge(d):
    poly(d, [(3, 3), (12, 3), (11, 13), (4, 13)], C, O)
    rect(d, (4, 2, 11, 4), W, O)
    ell(d, (5, 9, 10, 12), S, O)
    line(d, [(5, 6), (10, 6)], K)
    line(d, [(6, 7), (10, 7)], K)
    line(d, [(4, 14), (11, 14)], R)

def i_powder(d):
    ell(d, (3, 5, 12, 13), (86, 76, 64, 255), O)
    rect(d, (5, 2, 10, 5), B, O)
    line(d, [(6, 4), (9, 4)], K)
    line(d, [(4, 9), (5, 11)], (180, 160, 130, 255))
    line(d, [(8, 9), (11, 9)], K)
    d.point((6, 7), fill=K); d.point((9, 11), fill=K)

def i_lead(d):
    poly(d, [(2, 8), (7, 5), (13, 7), (12, 11), (5, 12)], A, O)
    ell(d, (6, 2, 11, 6), S, O)
    ell(d, (10, 3, 14, 7), D, O)
    line(d, [(2, 8), (7, 5)], W)

def i_flint(d):
    poly(d, [(2, 9), (6, 5), (12, 6), (14, 10), (9, 13), (4, 12)], A, O)
    line(d, [(5, 8), (8, 7)], S)
    line(d, [(11, 4), (13, 2)], Y)
    d.point((14, 5), fill=Y)
    d.point((12, 2), fill=(238, 220, 120, 255))

def i_tool(d):
    line(d, [(3, 13), (10, 5)], B, 2)
    line(d, [(4, 13), (10, 6)], T, 1)
    rect(d, (8, 2, 13, 6), S, O)
    line(d, [(9, 3), (12, 5)], W)
    rect(d, (2, 12, 5, 14), K, O)

def i_pouch(d):
    poly(d, [(3, 5), (12, 5), (13, 13), (2, 13)], M, O)
    poly(d, [(3, 5), (12, 5), (11, 8), (4, 8)], T, O)
    rect(d, (7, 8, 9, 10), Y, O)
    line(d, [(4, 12), (11, 12)], K)
    line(d, [(5, 3), (10, 3)], K)

# -------------------- 服饰 --------------------
def i_hat(d):
    poly(d, [(4, 2), (12, 2), (13, 9), (3, 9)], D, O)
    ell(d, (2, 8, 14, 11), K, O)
    rect(d, (6, 4, 10, 6), Y, O)
    line(d, [(5, 4), (5, 8)], S)
    rect(d, (6, 8, 10, 9), R)

def i_coat(d):
    poly(d, [(4, 3), (12, 3), (14, 6), (13, 13), (10, 13), (8, 10), (6, 13), (3, 13), (2, 6)], G, O)
    line(d, [(8, 4), (8, 10)], D)
    line(d, [(5, 5), (7, 5)], R)
    line(d, [(9, 5), (11, 5)], R)
    rect(d, (8, 5, 9, 7), Y)

def i_trousers(d):
    poly(d, [(4, 2), (12, 2), (12, 14), (9, 14), (8, 8), (7, 14), (4, 14)], D, O)
    rect(d, (4, 2, 12, 4), G, O)
    line(d, [(8, 5), (8, 8)], K)

def i_boots(d):
    poly(d, [(3, 2), (7, 2), (7, 10), (12, 10), (12, 13), (2, 13)], B, O)
    poly(d, [(9, 5), (13, 5), (14, 12), (12, 13), (10, 10)], M, O)
    line(d, [(3, 12), (11, 12)], K)
    line(d, [(4, 4), (4, 9)], T)

def i_gloves(d):
    poly(d, [(3, 4), (12, 4), (13, 10), (10, 13), (4, 13), (2, 10)], C, O)
    line(d, [(5, 5), (5, 0)], C, 2)
    line(d, [(8, 5), (8, 0)], C, 2)
    line(d, [(11, 5), (11, 2)], C, 2)
    line(d, [(3, 10), (12, 10)], T)

def i_shirt(d):
    poly(d, [(4, 3), (12, 3), (14, 7), (12, 9), (12, 13), (4, 13), (4, 9), (2, 7)], C, O)
    poly(d, [(6, 3), (8, 6), (10, 3)], W, O)
    line(d, [(8, 6), (8, 12)], T)
    d.point((8, 8), fill=K)

def i_backpack(d):
    rect(d, (3, 4, 13, 14), M, O)
    ell(d, (4, 2, 12, 6), T, O)
    rect(d, (5, 6, 11, 9), B, O)
    line(d, [(6, 7), (10, 7)], Y)
    line(d, [(5, 11), (11, 11)], K)
    line(d, [(2, 5), (2, 11)], K, 2)

def i_bedroll(d):
    ell(d, (2, 5, 14, 11), T, O)
    ell(d, (3, 6, 13, 10), B)
    line(d, [(4, 5), (4, 11)], K, 2)
    line(d, [(10, 5), (10, 11)], K, 2)
    line(d, [(2, 8), (13, 8)], (210, 180, 120, 255))

def i_belt(d):
    line(d, [(1, 7), (14, 7)], M, 4)
    rect(d, (6, 5, 10, 10), Y, O)
    rect(d, (7, 6, 9, 9), K)
    line(d, [(1, 5), (14, 5)], K)
    line(d, [(1, 10), (14, 10)], K)

def i_saddle(d):
    poly(d, [(2, 6), (6, 3), (11, 4), (14, 8), (11, 12), (4, 12)], M, O)
    poly(d, [(4, 5), (7, 4), (10, 6), (7, 8)], T)
    line(d, [(2, 6), (1, 13)], K, 2)
    line(d, [(14, 8), (15, 13)], K, 2)
    rect(d, (7, 8, 9, 10), Y, O)

def i_messkit(d):
    rect(d, (3, 6, 12, 13), S, O)
    ell(d, (3, 4, 12, 9), S, O)
    ell(d, (4, 5, 11, 7), D)
    line(d, [(12, 7), (15, 5)], S, 2)
    line(d, ([(4, 11), (11, 11)]), (210, 210, 200, 255))
    line(d, [(5, 8), (10, 8)], (90, 100, 108, 255))

# -------------------- 医疗 --------------------
def i_bandage(d):
    ell(d, (2, 4, 13, 13), W, O)
    ell(d, (5, 7, 10, 12), C, O)
    line(d, [(6, 9), (9, 9)], T)
    rect(d, (6, 3, 9, 5), R, O)

def i_medicine(d):
    rect(d, (4, 5, 11, 14), (70, 90, 80, 255), O)
    rect(d, (6, 2, 9, 5), (70, 90, 80, 255), O)
    rect(d, (6, 1, 9, 2), B, O)
    rect(d, (6, 8, 9, 10), W)
    line(d, [(7, 9), (8, 9)], R)
    line(d, [(7, 8), (8, 8)], R)
    line(d, [(7, 7), (7, 10)], R)
    line(d, [(8, 8), (8, 10)], R)

def i_surgery(d):
    line(d, [(2, 13), (10, 5)], S, 2)
    line(d, [(10, 5), (14, 1)], W, 1)
    line(d, [(9, 10), (14, 10)], S, 2)
    poly(d, [(8, 10), (10, 5), (12, 10)], D, O)
    line(d, [(4, 14), (8, 14)], K, 2)

def i_medkit(d):
    rect(d, (2, 3, 13, 13), B, O)
    rect(d, (3, 2, 12, 4), T, O)
    rect(d, (6, 7, 9, 8), W)
    rect(d, (7, 5, 8, 10), W)
    rect(d, (5, 5, 5, 5), K)
    line(d, [(2, 12), (13, 12)], K)

def i_splint(d):
    line(d, [(3, 13), (11, 3)], T, 2)
    line(d, [(5, 13), (13, 3)], T, 2)
    line(d, [(2, 7), (14, 7)], C, 2)
    line(d, [(2, 11), (14, 11)], C, 2)
    d.point((3, 5), fill=O); d.point((12, 12), fill=O)

# -------------------- 工具/杂物 --------------------
def i_lantern(d):
    rect(d, (4, 4, 11, 13), D, O)
    rect(d, (5, 6, 10, 11), Y, O)
    rect(d, (5, 8, 10, 9), (246, 224, 130, 255))
    ell(d, (5, 1, 10, 5), S, O)
    line(d, [(7, 2), (7, 4)], K)
    line(d, [(4, 13), (11, 13)], K)
    line(d, [(3, 6), (4, 6)], K)

def i_firekit(d):
    ell(d, (2, 8, 13, 14), M, O)
    rect(d, (4, 6, 11, 10), B, O)
    line(d, [(4, 12), (11, 12)], K)
    poly(d, [(8, 1), (13, 4), (11, 7), (8, 4)], S, O)
    d.point((13, 2), fill=Y); d.point((14, 3), fill=Y); d.point((12, 1), fill=W)

def i_rope(d):
    ell(d, (3, 3, 13, 13), B, O)
    ell(d, (5, 5, 11, 11), T, O)
    ell(d, (7, 7, 9, 9), (0, 0, 0, 0), O)
    line(d, [(4, 4), (12, 4)], (200, 170, 110, 255))
    line(d, [(6, 12), (10, 12)], K)
    line(d, [(12, 9), (15, 11)], T, 2)

def i_lock(d):
    ell(d, (4, 1, 12, 9), (0, 0, 0, 0), O)
    rect(d, (3, 7, 13, 14), D, O)
    rect(d, (4, 8, 12, 10), S)
    rect(d, (7, 9, 9, 12), K, O)
    d.point((8, 13), fill=Y)

def i_coin(d):
    ell(d, (2, 2, 14, 14), Y, O)
    ell(d, (4, 4, 12, 12), (232, 198, 108, 255), (150, 112, 40, 255))
    line(d, [(8, 4), (8, 12)], (150, 112, 40, 255))
    d.point((6, 6), fill=W); d.point((10, 10), fill=(150, 112, 40, 255))

def i_document(d):
    poly(d, [(3, 2), (12, 2), (13, 4), (13, 14), (3, 14)], C, O)
    rect(d, (3, 2, 4, 14), B)
    line(d, [(5, 5), (11, 5)], K)
    line(d, [(5, 7), (11, 7)], K)
    line(d, [(5, 9), (10, 9)], K)
    line(d, [(5, 11), (9, 11)], K)
    ell(d, (9, 10, 11, 12), R, O)

def i_pot(d):
    ell(d, (3, 5, 13, 13), M, O)
    ell(d, (4, 4, 12, 8), B, O)
    ell(d, (5, 5, 11, 7), K)
    line(d, [(2, 8), (4, 8)], K, 2)
    line(d, [(12, 8), (14, 8)], K, 2)
    line(d, [(5, 11), (11, 11)], T)

def i_cross(d):
    line(d, [(8, 1), (8, 14)], Y, 3)
    line(d, [(4, 5), (12, 5)], Y, 3)
    line(d, [(8, 1), (8, 14)], (240, 212, 130, 255), 1)
    ell(d, (7, 6, 9, 8), W, O)
    ell(d, (2, 12, 5, 15), S, O)
    ell(d, (11, 12, 14, 15), S, O)

def i_wood(d):
    ell(d, (2, 5, 14, 11), B, O)
    ell(d, (3, 6, 13, 10), T)
    line(d, [(5, 6), (5, 10)], K)
    line(d, [(9, 6), (9, 10)], K)
    line(d, [(2, 8), (14, 8)], (200, 168, 110, 255))
    ell(d, (1, 6, 4, 10), T, O)

def i_metal(d):
    poly(d, [(2, 8), (5, 5), (13, 5), (11, 8), (8, 11), (2, 11)], S, O)
    poly(d, [(5, 5), (13, 5), (11, 8), (4, 8)], W, O)
    line(d, [(4, 10), (10, 10)], D)
    line(d, [(7, 6), (10, 6)], D)

def i_cloth(d):
    poly(d, [(2, 5), (12, 4), (14, 9), (4, 12)], C, O)
    line(d, [(3, 8), (12, 6)], T)
    line(d, [(5, 10), (13, 8)], T)
    line(d, [(2, 5), (4, 12)], W)

def i_material(d):
    ell(d, (2, 6, 12, 14), A, O)
    poly(d, [(2, 8), (6, 3), (13, 5), (14, 9), (9, 11)], (132, 122, 104, 255), O)
    line(d, [(5, 5), (10, 6)], S)
    line(d, [(4, 11), (8, 12)], K)
    d.point((11, 8), fill=E)

def i_soap(d):
    rect(d, (2, 7, 13, 12), C, O)
    rect(d, (3, 6, 12, 8), W, O)
    ell(d, (10, 2, 13, 5), (190, 220, 230, 255), O)
    ell(d, (5, 2, 8, 5), (170, 200, 210, 255), O)
    line(d, [(5, 10), (10, 10)], T)

def i_trinket(d):
    ell(d, (3, 1, 13, 11), Y, O)
    ell(d, (5, 3, 11, 9), (0, 0, 0, 0), O)
    ell(d, (6, 4, 10, 8), (160, 60, 120, 255), O)
    line(d, [(8, 10), (8, 13)], Y)
    ell(d, (6, 13, 10, 15), Y, O)

def i_club(d):
    line(d, [(3, 14), (9, 6)], B, 3)
    ell(d, (8, 2, 14, 8), T, O)
    line(d, [(10, 4), (12, 6)], K)
    line(d, [(4, 13), (5, 14)], K)

def i_default(d):
    rect(d, (2, 4, 13, 13), B, O)
    rect(d, (3, 3, 12, 6), T, O)
    line(d, [(2, 8), (13, 8)], K)
    line(d, ([(8, 4), (8, 13)]), K)
    rect(d, (6, 10, 9, 12), Y, O)


ICONS = {
    "bread": i_bread, "sack": i_sack, "produce": i_produce, "meat": i_meat,
    "fish": i_fish, "egg": i_egg, "cheese": i_cheese, "bottle": i_bottle,
    "cup": i_cup, "bowl": i_bowl, "jar": i_jar, "canteen": i_canteen,
    "firearm": i_firearm, "blade": i_blade, "axe": i_axe, "lance": i_lance,
    "club": i_club, "cannon": i_cannon, "shell": i_shell, "wagon": i_wagon,
    "cartridge": i_cartridge, "powder": i_powder, "lead": i_lead, "flint": i_flint,
    "tool": i_tool, "pouch": i_pouch, "hat": i_hat, "coat": i_coat,
    "trousers": i_trousers, "boots": i_boots, "gloves": i_gloves, "shirt": i_shirt,
    "backpack": i_backpack, "bedroll": i_bedroll, "belt": i_belt, "saddle": i_saddle,
    "messkit": i_messkit, "bandage": i_bandage, "medicine": i_medicine, "surgery": i_surgery,
    "medkit": i_medkit, "splint": i_splint, "lantern": i_lantern, "firekit": i_firekit,
    "rope": i_rope, "lock": i_lock, "coin": i_coin, "document": i_document,
    "pot": i_pot, "cross": i_cross, "wood": i_wood, "metal": i_metal,
    "cloth": i_cloth, "material": i_material, "soap": i_soap, "trinket": i_trinket,
    "default": i_default,
}

def icon_for(item_id, item):
    prefix = item_id[0]
    n = int(item_id[1:])
    if prefix == "W":
        return "firearm"
    if prefix == "C":
        if n in (26, 27, 28, 29):
            return "lance"
        if n in (30, 31, 32, 33):
            return "axe"
        if n == 35:
            return "club"
        return "blade"
    if prefix == "H":
        if n <= 20:
            return "cannon"
        if n <= 25:
            return "shell"
        return "wagon"
    if prefix == "D":
        if n <= 4 or n in (27, 28):
            return "powder"
        if 5 <= n <= 10:
            return "cartridge"
        if 11 <= n <= 16:
            return "lead"
        if 17 <= n <= 22 or n == 29 or 31 <= n <= 35:
            return "tool"
        if 23 <= n <= 25:
            return "flint"
        if n == 26:
            return "rope"
        if n == 30:
            return "pouch"
    if prefix == "F":
        if n in (1, 2, 3):
            return "bread"
        if n in (4, 6, 7, 19, 20):
            return "sack"
        if n in (5, 15, 16, 17, 18):
            return "produce"
        if 8 <= n <= 11:
            return "meat"
        if n == 12:
            return "egg"
        if n == 13:
            return "cheese"
        if n == 14:
            return "fish"
        if n in (21, 22, 25):
            return "bottle"
        if n in (23, 24):
            return "cup"
        if n == 26:
            return "canteen"
        if n in (27, 30):
            return "jar"
        if n in (28, 29):
            return "bowl"
    if prefix == "M":
        if 1 <= n <= 5:
            return "bandage"
        if 6 <= n <= 13:
            return "surgery"
        if 14 <= n <= 20 or n == 23:
            return "medicine"
        if n in (21, 22):
            return "medkit"
        if n == 24:
            return "pot"
        if n == 25:
            return "splint"
    if prefix == "T":
        if n in (19, 20, 21, 26):
            return "firekit"
        if n in (22, 23, 24, 25, 54):
            return "lantern"
        if n == 27:
            return "rope"
        if n in (28, 32):
            return "lock"
        if n in (35, 36):
            return "wood"
        if n in (37, 38, 44, 45, 46):
            return "material"
        if n in (39, 40):
            return "cloth"
        if n in (41, 42, 43):
            return "metal"
        if 47 <= n <= 53:
            return "soap"
        if 55 <= n <= 62:
            return "coin"
        if 63 <= n <= 70:
            return "document"
        if n == 71:
            return "sack"
        if n == 72:
            return "pot"
        if n == 73:
            return "bottle"
        if n == 74:
            return "cross"
        if n == 75:
            return "trinket"
        return "tool"
    if prefix == "U":
        if n <= 8 or n in (32, 34):
            return "hat"
        if n == 9 or 10 <= n <= 18 or n == 31 or n == 33 or 36 <= n <= 38 or n == 40:
            return "coat"
        if n in (12, 13, 35, 39):
            return "coat"
        if n in (19, 20, 21, 23, 25, 26):
            return "trousers"
        if n in (22, 24):
            return "boots"
        if n in (27, 28, 29):
            return "shirt"
        if n == 30:
            return "gloves"
        if n in (41, 42, 43, 45, 55, 56, 60):
            return "pouch"
        if n == 44:
            return "backpack"
        if n == 46:
            return "canteen"
        if 47 <= n <= 52:
            return "belt"
        if n in (53, 54):
            return "bedroll"
        if n == 57:
            return "saddle"
        if n == 58:
            return "messkit"
        if n == 59:
            return "tool"
        if n == 60:
            return "pouch"
    return "default"

def main():
    os.makedirs(ICON_DIR, exist_ok=True)
    # 生成所有图标（统一 16×16，透明底）
    for key, func in ICONS.items():
        img = canvas()
        d = ImageDraw.Draw(img)
        func(d)
        img.save(os.path.join(ICON_DIR, key + ".png"))
    # 读取物品表，写入 icon 字段
    with open(ITEMS_JSON, encoding="utf-8") as f:
        data = json.load(f)
    missing = []
    used = {}
    for item_id, item in data["items"].items():
        key = icon_for(item_id, item)
        if key not in ICONS:
            missing.append(item_id)
            key = "default"
        item["icon"] = key
        used[key] = used.get(key, 0) + 1
    if missing:
        print("ERROR missing icon:", missing)
        sys.exit(1)
    with open(ITEMS_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=False)
    # 联系表：所有图标放大 5 倍 + 英文键名
    keys = sorted(ICONS.keys())
    cols = 8
    cell = 100
    rows = (len(keys) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell, rows * cell), (34, 28, 22, 255))
    sd = ImageDraw.Draw(sheet)
    for idx, key in enumerate(keys):
        img = Image.open(os.path.join(ICON_DIR, key + ".png")).convert("RGBA")
        img = img.resize((80, 80), Image.NEAREST)
        x = (idx % cols) * cell + 10
        y = (idx // cols) * cell + 6
        sheet.alpha_composite(img, (x, y))
        sd.text((idx % cols * cell + 10, idx // cols * cell + 88), key, fill=(230, 220, 190, 255))
    os.makedirs(os.path.dirname(CONTACT), exist_ok=True)
    sheet.save(CONTACT)
    print("icons", len(ICONS))
    print("item icon usage:", json.dumps(used, ensure_ascii=False, sort_keys=True))
    print("contact sheet:", CONTACT)

if __name__ == "__main__":
    main()
