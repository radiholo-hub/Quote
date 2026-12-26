#!/usr/bin/env python3
"""《海邊那一天》歌詞 MV 產生器 (1080x1920, 30fps, 直式短影音)

用法:
  python3 make_video.py --stills 0,5,40      # 輸出預覽 PNG 到 out/stills
  python3 make_video.py --render             # 完整輸出 out/beach_day_mv.mp4
  python3 make_video.py --render --page-name "你的粉絲頁名稱"

歌詞時間軸 LINES 在下方,想微調就改秒數再重新輸出即可。
"""
import argparse, math, os, subprocess, sys, wave, shutil
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
AUDIO_DUR = 111.43
TOTAL = 116.0                      # 歌曲結束後多留 ~4.5 秒放「追蹤粉絲頁」結尾畫面
END_CARD_T = 109.3

# ---------------------------------------------------------------- 設定
CFG = dict(
    page_name="",                                  # 粉絲頁名稱,留空就只顯示通用文案
    slogan="每天一首歌,輕鬆學英文",
    title="海邊那一天",
    tagline="唱一遍,5 個過去式動詞就記住",
)

INTER = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
INTERX = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
ZH = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
EMO = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
NAVY = (27, 42, 73, 255)
LEMON = (255, 225, 77, 255)

VERBS = [("go", "went", (255, 94, 91)), ("come", "came", (255, 170, 0)),
         ("see", "saw", (30, 190, 175)), ("eat", "ate", (255, 105, 180)),
         ("drink", "drank", (70, 150, 235))]

# (start, end, kind, en_or_big, zh, verb_tags)
#   kind: 'en' / 'zh' / 'big'(大字動詞卡 + 下方中文)
LINES = [
    # intro
    (2.7, 3.6, 'zh', None, "還記得嗎?", []),
    (4.4, 5.6, 'zh', None, "海邊那一天。", []),
    (6.1, 7.0, 'zh', None, "按下倒帶,", []),
    (7.2, 9.0, 'zh', None, "把昨天唱一遍。", []),
    # verse 1
    (9.6, 11.7, 'en', "Go, went — I went to the beach.", None, [0]),
    (11.8, 13.8, 'zh', None, "昨天去了海邊。", [0]),
    (13.9, 16.0, 'en', "Come, came — You came with me.", None, [1]),
    (16.1, 17.9, 'zh', None, "你也和我一起。", [1]),
    (18.3, 20.3, 'en', "See, saw — We saw the blue sea.", None, [2]),
    (20.4, 22.4, 'zh', None, "藍色的海,眼前的你。", [2]),
    (22.8, 24.6, 'en', "Eat, ate — We ate ice cream.", None, [3]),
    (24.7, 26.9, 'zh', None, "冰淇淋融化,笑聲沒停。", [3]),
    (27.2, 29.0, 'en', "Drink, drank — We drank iced tea.", None, [4]),
    (29.0, 31.0, 'zh', None, "喝著冰茶,吹著海風,", [4]),
    (31.1, 33.8, 'zh', None, "那一天,還記得清。", []),
    # chorus 1
    (34.6, 36.4, 'en', "Went to the beach,", None, [0]),
    (36.8, 38.5, 'en', "You came with me.", None, [1]),
    (38.8, 40.4, 'en', "Saw the blue sea,", None, [2]),
    (40.5, 42.1, 'en', "Ate ice cream,", None, [3]),
    (42.3, 43.9, 'en', "Drank iced tea.", None, [4]),
    (43.9, 45.7, 'zh', None, "一口冰茶,一口夏天,", []),
    (45.8, 47.9, 'zh', None, "把昨天,再唱一遍。", []),
    (48.3, 50.0, 'en', "Went, came, saw,", None, [0, 1, 2]),
    (50.0, 51.5, 'en', "Ate and drank.", None, [3, 4]),
    (51.6, 53.0, 'zh', None, "海邊那一天,", []),
    (53.0, 55.2, 'zh', None, "你還記得哪一段?", []),
    # verse 2 (call & response)
    (55.8, 57.5, 'big', "GO → WENT", "去,是 go — 昨天 went!", [0]),
    (57.5, 58.9, 'big', "COME → CAME", "來,是 come — 昨天 came!", [1]),
    (58.9, 60.1, 'big', "SEE → SAW", "看見是 see — 昨天 saw!", [2]),
    (60.1, 61.3, 'big', "EAT → ATE", "吃是 eat — 昨天 ate!", [3]),
    (61.3, 62.4, 'big', "DRINK → DRANK", "喝是 drink — 昨天 drank!", [4]),
    (62.4, 63.6, 'en', "Went, came, saw, Ate and drank.", None, [0, 1, 2, 3, 4]),
    (63.7, 66.0, 'zh', None, "五個動詞,五個昨天的片段。", []),
    # instrumental break -> recap
    (66.4, 67.6, 'big', "WENT", "去了", [0]),
    (67.6, 68.8, 'big', "CAME", "來了", [1]),
    (68.8, 70.0, 'big', "SAW", "看見了", [2]),
    (70.0, 71.2, 'big', "ATE", "吃了", [3]),
    (71.2, 72.4, 'big', "DRANK", "喝了", [4]),
    (72.4, 73.2, 'zh', None, "副歌再來一次!", []),
    # final chorus
    (73.3, 75.0, 'en', "Went to the beach,", None, [0]),
    (75.2, 77.0, 'en', "You came with me.", None, [1]),
    (77.4, 79.0, 'en', "Saw the blue sea,", None, [2]),
    (79.1, 80.5, 'en', "Ate ice cream,", None, [3]),
    (80.6, 82.3, 'en', "Drank iced tea.", None, [4]),
    (82.4, 84.3, 'zh', None, "一口冰茶,一口夏天,", []),
    (84.4, 86.4, 'zh', None, "把昨天,再唱一遍。", []),
    (86.8, 88.4, 'en', "Went, came, saw,", None, [0, 1, 2]),
    (88.5, 90.1, 'en', "Ate and drank.", None, [3, 4]),
    (90.3, 91.9, 'zh', None, "海邊那一天,", []),
    (92.0, 94.4, 'zh', None, "留在這首歌裡面。", []),
    # outro
    (95.4, 96.6, 'big', "GO? WENT!", None, [0]),
    (96.6, 97.7, 'big', "COME? CAME!", None, [1]),
    (97.7, 98.8, 'big', "SEE? SAW!", None, [2]),
    (98.8, 99.9, 'big', "EAT? ATE!", None, [3]),
    (99.9, 101.4, 'big', "DRINK? DRANK!", None, [4]),
    (101.6, 103.7, 'zh', None, "一口冰茶,一口夏天,", []),
    (103.8, 105.6, 'zh', None, "把昨天,", []),
    (106.4, 109.2, 'zh', None, "再唱一遍。", []),
]
# 讓中文標點顯示成全形(原始檔用半形逗號/驚嘆號好打字)
def fw(s):
    return s.replace(",", "\uff0c").replace("?", "\uff1f").replace("!", "\uff01") if s else s

SECT = [(0, 'aqua'), (34.2, 'sunset'), (55.4, 'violet'), (73.0, 'sunset'),
        (95.0, 'aqua'), (END_CARD_T, 'pink')]
PAL = {'aqua': ((120, 222, 246), (255, 240, 176)),
       'sunset': ((255, 128, 118), (255, 214, 102)),
       'violet': ((128, 104, 240), (92, 200, 250)),
       'pink': ((255, 112, 168), (255, 204, 120))}
TEXTCOL = [(255, 122, 112), (255, 206, 50), (70, 235, 215), (255, 140, 205), (130, 200, 255)]   # 歌詞上色用(較亮、描邊上也清楚)
BURSTS = [34.6, 73.3, 55.8, 95.4, END_CARD_T + 0.2]


# ---------------------------------------------------------------- 小工具
@lru_cache(None)
def font(path, size, idx=0):
    return ImageFont.truetype(path, size, index=idx)

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)

def back(x):
    x = clamp(x)
    c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

def paste(img, layer, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if scale != 1.0:
        w, h = layer.size
        layer = layer.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.BILINEAR)
    if rot:
        layer = layer.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1.0:
        lut = [int(i * alpha) for i in range(256)]
        a = layer.getchannel('A').point(lut)
        layer = layer.copy(); layer.putalpha(a)
    w, h = layer.size
    x, y = int(cx - w / 2), int(cy - h / 2)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    if (x0, y0, x1, y1) != (x, y, x + w, y + h):
        layer = layer.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    img.alpha_composite(layer, (x0, y0))

def wlen(fnt, txt, gap):
    ws = txt.split(' ')
    return sum(fnt.getlength(w) for w in ws) + gap * (len(ws) - 1)

def text_img(txt, fnt, fill, stroke=NAVY, sw=8, shadow=False, pad=34, wgap=None):
    l, t, r, b = fnt.getbbox(txt, stroke_width=sw)
    if wgap is None:
        w, h = r - l + 2 * pad, b - t + 2 * pad
        words, xs = [txt], [pad - l]
    else:                                   # 英文:單字之間手動加大間距,避免描邊後黏在一起
        words = txt.split(' '); xs = []; x = 0.0
        for wd in words:
            xs.append(pad + sw + x); x += fnt.getlength(wd) + wgap
        w, h = int(x - wgap) + 2 * sw + 2 * pad, b - t + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        for wd, x in zip(words, xs):
            sd.text((x, pad - t + 9), wd, font=fnt, fill=(10, 25, 70, 150), stroke_width=sw, stroke_fill=(10, 25, 70, 150))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(5)))
    d = ImageDraw.Draw(im)
    for wd, x in zip(words, xs):
        d.text((x, pad - t), wd, font=fnt, fill=fill, stroke_width=sw, stroke_fill=stroke)
    return im

@lru_cache(None)
def emoji(ch, size):
    f = font(EMO, 109)
    im = Image.new('RGBA', (136, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=f, embedded_color=True)
    im = im.crop(im.getbbox() or (0, 0, 136, 128))
    s = size / max(im.size)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


# ---------------------------------------------------------------- 音訊特徵
NB = 28
def load_audio_features():
    w = wave.open(os.path.join(HERE, 'out', 'song16k.wav'))
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    sr = 16000; n = 1024; hop = sr / FPS
    nf = int(TOTAL * FPS) + 2
    win = np.hanning(n)
    edges = np.geomspace(50, 7000, NB + 1)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    idx = [np.where((freqs >= edges[i]) & (freqs < edges[i + 1]))[0] for i in range(NB)]
    out = np.zeros((nf, NB), np.float32)
    for f in range(nf):
        s = int(f * hop)
        seg = a[s:s + n]
        if len(seg) < n:
            continue
        sp = np.abs(np.fft.rfft(seg * win))
        out[f] = [sp[i].mean() if len(i) else 0 for i in idx]
    out = np.log1p(out * 30)
    out /= np.percentile(out, 97, axis=0, keepdims=True) + 1e-6
    out = np.clip(out, 0, 1.15)
    sm = np.zeros_like(out)           # 快速上升、緩慢下降
    for f in range(nf):
        prev = sm[f - 1] if f else 0
        sm[f] = np.maximum(out[f], prev * 0.82)
    return sm


# ---------------------------------------------------------------- 歌詞圖層
def wrap2(words):
    best, bd = 1, 1e9
    for i in range(1, len(words)):
        d = abs(len(" ".join(words[:i])) - len(" ".join(words[i:])))
        if d < bd: best, bd = i, d
    return [" ".join(words[:best]), " ".join(words[best:])]

class LineGfx:
    """一句歌詞: base(白字+陰影) 與 hi(上色字) 兩層,供卡拉OK逐字變色。"""
    def __init__(self, text, lang, color):
        self.rows = []
        maxw = W - 110
        if lang == 'en':
            rows = None
            for size in range(100, 79, -4):
                f = font(INTERX, size)
                if wlen(f, text, f.getlength(' ') + size * 0.10) <= maxw: rows = [text]; break
            if rows is None:
                if ' — ' in text:
                    a_, b_ = text.split(' — '); rows = [a_ + ' —', b_]
                else:
                    rows = wrap2(text.split())
                for size in range(100, 50, -4):
                    f = font(INTERX, size)
                    if max(wlen(f, r, f.getlength(' ') + size * 0.10) for r in rows) <= maxw: break
            sw = max(6, size // 13); fnt = font(INTERX, size)
            wgap = fnt.getlength(' ') + size * 0.10
            self.two_rows = len(rows) > 1
        else:
            for size in range(92, 50, -4):
                fnt = font(ZH, size)
                if fnt.getlength(text) <= maxw: break
            rows = [text]; sw = max(7, size // 9); wgap = None
            self.two_rows = False
        tot = sum(len(r) for r in rows)
        base_rows, hi_rows = [], []
        for r in rows:
            base_rows.append(text_img(r, fnt, (255, 255, 255, 255), sw=sw, shadow=True, wgap=wgap))
            hi_rows.append(text_img(r, fnt, color + (255,) if len(color) == 3 else color, sw=sw, wgap=wgap))
        gap = -int(size * 0.22)
        wmax = max(b.width for b in base_rows)
        hh = sum(b.height for b in base_rows) + gap * (len(rows) - 1)
        self.base = Image.new('RGBA', (wmax, hh), (0, 0, 0, 0))
        self.hi = Image.new('RGBA', (wmax, hh), (0, 0, 0, 0))
        y = 0; acc = 0; self.parts = []
        for b, hi, r in zip(base_rows, hi_rows, rows):
            x = (wmax - b.width) // 2
            self.base.alpha_composite(b, (x, y))
            self.hi.alpha_composite(hi, (x, y))
            self.parts.append((x, y, b.width, b.height, acc / tot, (acc + len(r)) / tot))
            acc += len(r); y += b.height + gap
        self.full = self.base.copy(); self.full.alpha_composite(self.hi)

    def frame(self, p):
        if p >= 1: return self.full
        if p <= 0: return self.base
        im = self.base.copy()
        for x, y, w, h, a, b in self.parts:
            q = clamp((p - a) / (b - a))
            if q <= 0: continue
            # 字有左右 pad,所以進度以內容寬度計
            pad = 34
            cw = int((w - 2 * pad) * q) + pad
            if q >= 1: cw = w
            region = self.hi.crop((x, y, x + cw, y + h))
            im.alpha_composite(region, (x, y))
        return im

_gfx = {}
def gfx_for(i):
    if i not in _gfx:
        s, e, kind, en, zh, tags = LINES[i]
        color = TEXTCOL[tags[0]] if len(tags) == 1 else LEMON[:3]
        if kind == 'zh': _gfx[i] = LineGfx(fw(zh), 'zh', color)
        elif kind == 'en': _gfx[i] = LineGfx(en, 'en', color)
        else:  # big: 中文字另外畫
            _gfx[i] = LineGfx(fw(zh), 'zh', color) if zh else None
    return _gfx[i]

@lru_cache(None)
def big_card(text, color):
    for size in range(124, 60, -4):
        f = font(INTER, size)
        if f.getlength(text) <= 800: break
    wd = max(520, int(f.getlength(text)) + 130); ht = 230
    pad = 40
    im = Image.new('RGBA', (wd + 2 * pad, ht + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 14, pad + wd, pad + ht + 14), 54, fill=(10, 25, 70, 130))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad + wd, pad + ht), 54, fill=color + (255,), outline=(255, 255, 255, 255), width=12)
    t = text_img(text, f, (255, 255, 255, 255), sw=max(8, size // 10), pad=10)
    im.alpha_composite(t, (pad + (wd - t.width) // 2, pad + (ht - t.height) // 2 - 4))
    return im


# ---------------------------------------------------------------- 靜態素材
class Assets:
    def __init__(self):
        cover = Image.open(os.path.join(HERE, 'out', 'cover.jpg')).convert('RGB')
        # 背景紋理: 蠟筆畫放大、模糊
        s = H / cover.height
        t = cover.resize((int(cover.width * s), H), Image.LANCZOS)
        t = t.crop(((t.width - W) // 2, 0, (t.width - W) // 2 + W, H)).filter(ImageFilter.GaussianBlur(14))
        self.tex = np.asarray(t, dtype=np.float32)
        # 封面卡片
        size = 470; pad = 60; bw = 16
        c = cover.resize((size, size), Image.LANCZOS)
        card = Image.new('RGBA', (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
        sh = Image.new('RGBA', card.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 18, pad + size, pad + size + 18), 56, fill=(10, 25, 70, 150))
        card = Image.alpha_composite(card, sh.filter(ImageFilter.GaussianBlur(14)))
        mask = Image.new('L', (size, size), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), 44, fill=255)
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((pad - bw, pad - bw, pad + size + bw, pad + size + bw), 60, fill=(255, 255, 255, 255))
        card.paste(c, (pad, pad), mask)
        self.card = card
        self.title = text_img(CFG['title'], font(ZH, 150), LEMON, sw=16, shadow=True, pad=40)
        self.tagline = text_img(fw(CFG['tagline']), font(ZH, 46), (255, 255, 255, 255), sw=7, shadow=True)
        # 浮動 emoji
        self.floaters = []
        rs = np.random.RandomState(7)
        for i, ch in enumerate("🍦🧋🐚🌊☀️⭐🐠🏖️🍦🧋🐚🐬"):
            self.floaters.append((ch, rs.uniform(30, W - 30), rs.uniform(55, 95), rs.uniform(0, 1),
                                  int(rs.uniform(64, 104)), rs.uniform(0, 6.28)))
        # 煙火
        self.conf = {}
        for bi, t0 in enumerate(BURSTS):
            r = np.random.RandomState(100 + bi)
            n = 46
            ang = r.uniform(0, 2 * np.pi, n); sp = r.uniform(380, 1100, n)
            cols = [(255, 94, 91), (255, 200, 40), (60, 200, 180), (255, 120, 190), (90, 160, 255), (255, 255, 255)]
            self.conf[bi] = [(math.cos(a) * s, math.sin(a) * s - 350, cols[r.randint(6)], r.uniform(10, 22), r.uniform(0, 6.28))
                             for a, s in zip(ang, sp)]
        self.chip_cache = {}
        pg = CFG['page_name']
        self.pill_text = f"追蹤「{pg}」" if pg else "追蹤粉絲頁  ·  " + fw(CFG['slogan'])

    def chip_text(self, s, size, fill):
        k = (s, size, fill)
        if k not in self.chip_cache:
            f = font(INTER, size)
            self.chip_cache[k] = text_img(s, f, fill, sw=max(4, size // 9), pad=12)
        return self.chip_cache[k]

ASSETS = None
FEAT = None


# ---------------------------------------------------------------- 畫面
def section_colors(t):
    idx = 0
    for i, (st, _) in enumerate(SECT):
        if t >= st - 0.4: idx = i
    name = SECT[idx][1]
    top, bot = [np.array(c, np.float32) for c in PAL[name]]
    if idx > 0:
        k = smooth((t - (SECT[idx][0] - 0.4)) / 0.8)
        ptop, pbot = [np.array(c, np.float32) for c in PAL[SECT[idx - 1][1]]]
        top = ptop * (1 - k) + top * k; bot = pbot * (1 - k) + bot * k
    return top, bot

def hsv(h):
    h = h % 1.0; i = int(h * 6); f = h * 6 - i
    q = 1 - f
    r, g, b = [(1, f, 0), (q, 1, 0), (0, 1, f), (0, q, 1), (f, 0, 1), (1, 0, q)][i % 6]
    return int(70 + 185 * r), int(70 + 185 * g), int(70 + 185 * b)

def wave_layer(arr, y0, amp, lam, speed, t, color, phase=0.0, foam=False):
    x = np.arange(W, dtype=np.float32)
    y = y0 + amp * np.sin(2 * np.pi * x / lam + speed * t + phase) + amp * 0.35 * np.sin(2 * np.pi * x / (lam * 0.47) - speed * 1.3 * t)
    r0 = int(y.min()) - 6
    rows = np.arange(r0, H, dtype=np.float32)[:, None]
    cov = np.clip(rows + 0.5 - y[None, :], 0, 1)[..., None]
    reg = arr[r0:H]
    col = np.array(color, np.float32)
    if foam:
        fo = np.clip(1 - np.abs(rows + 0.5 - y[None, :] - 4) / 4.5, 0, 1)[..., None] * 0.75
        reg[:] = reg * (1 - cov) + col * cov
        reg[:] = reg * (1 - fo) + 255 * fo
    else:
        reg[:] = reg * (1 - cov) + col * cov

def render_frame(fi):
    t = fi / FPS
    A = ASSETS
    f = min(fi, len(FEAT) - 1)
    bands = FEAT[f]
    bass = float(bands[:5].mean())
    # --- 背景
    top, bot = section_colors(t)
    v = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    grad = top[None, None, :] * (1 - v) + bot[None, None, :] * v
    arr = grad * 0.90 + A.tex * 0.10
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert('RGBA')
    d = ImageDraw.Draw(img)
    # 太陽
    sc = 2; R = 118
    sun = Image.new('RGBA', (2 * R * sc + 40, 2 * R * sc + 40), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun); c = sun.width // 2
    rot = t * 0.35
    for k in range(14):
        a = rot + k * 2 * math.pi / 14
        r1 = (80 + 8 * bass * 6) * sc; r2 = (46) * sc
        sd.polygon([(c + math.cos(a - 0.11) * r2, c + math.sin(a - 0.11) * r2),
                    (c + math.cos(a) * r1 * 1.38, c + math.sin(a) * r1 * 1.38),
                    (c + math.cos(a + 0.11) * r2, c + math.sin(a + 0.11) * r2)], fill=(255, 196, 40, 255))
    sd.ellipse((c - 58 * sc, c - 58 * sc, c + 58 * sc, c + 58 * sc), fill=(255, 214, 50, 255), outline=(255, 240, 150, 255), width=6)
    sd.ellipse((c - 22 * sc, c - 12 * sc, c - 12 * sc, c - 2 * sc), fill=NAVY)
    sd.ellipse((c + 12 * sc, c - 12 * sc, c + 22 * sc, c - 2 * sc), fill=NAVY)
    sd.arc((c - 24 * sc, c - 8 * sc, c + 24 * sc, c + 28 * sc), 20, 160, fill=NAVY, width=7)
    sun = sun.resize((sun.width // sc, sun.height // sc), Image.LANCZOS)
    paste(img, sun, 105, 150)
    # 浮動 emoji
    for ch, x0, spd, ph, sz, p2 in A.floaters:
        y = H + 120 - ((t * spd + ph * (H + 300)) % (H + 300))
        x = x0 + 34 * math.sin(t * 0.9 + p2)
        paste(img, emoji(ch, sz), x, y, alpha=0.62, rot=10 * math.sin(t * 0.7 + p2))
    # 頻譜
    bw_, gp = 26, 12; x0 = (W - (NB * bw_ + (NB - 1) * gp)) // 2
    for i in range(NB):
        h = 26 + 190 * float(bands[i]) ** 1.2
        x = x0 + i * (bw_ + gp)
        d.rounded_rectangle((x, 1810 - h, x + bw_, 1830), 13, fill=hsv(i / NB * 0.85 + t * 0.05) + (235,))
    # 海浪 (numpy AA)
    arr = np.array(img.convert('RGB'), dtype=np.float32)
    wave_layer(arr, 1800, 16, 540, 1.6, t, (80, 188, 240), 0.0)
    wave_layer(arr, 1838, 20, 400, -1.9, t, (36, 146, 222), 1.7, foam=True)
    wave_layer(arr, 1876, 22, 300, 2.3, t, (14, 104, 190), 3.1, foam=True)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert('RGBA')
    d = ImageDraw.Draw(img)

    # --- 標題 / 封面
    k = back(t / 0.6)
    paste(img, A.title, W / 2, 262, scale=0.85 + 0.15 * k + 0.02 * bass, alpha=1.0)
    paste(img, A.tagline, W / 2, 372, scale=1.0)
    paste(img, A.card, W / 2, 660, scale=1 + 0.05 * bass * 1.4, rot=3.2 * math.sin(t * 1.7))

    # --- 動詞晶片
    cw, ch_, cg = 186, 122, 14
    cx0 = (W - (5 * cw + 4 * cg)) / 2
    for i, (lem, past, col) in enumerate(VERBS if t < END_CARD_T - 0.3 else []):
        intro = min(s for (s, e, k, en, zh, tg) in LINES if i in tg)
        active = [(s, e) for (s, e, k, en, zh, tg) in LINES if i in tg and s <= t < e]
        pulse = 0.0
        if active:
            s, e = active[0]
            pulse = 0.06 + 0.12 * max(0.0, 1 - (t - s) / 0.45)
        cx = cx0 + i * (cw + cg) + cw / 2; cy = 962
        on = t >= intro
        layer = Image.new('RGBA', (cw + 20, ch_ + 20), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        if on:
            ld.rounded_rectangle((10, 10, 10 + cw, 10 + ch_), 34, fill=col + (255,), outline=(255, 255, 255, 255), width=6)
            lt = A.chip_text(lem, 30, (255, 255, 255, 230)); pt = A.chip_text(past.upper(), 44 if len(past) < 5 else 38, (255, 255, 255, 255))
            layer.alpha_composite(lt, (10 + (cw - lt.width) // 2, 8 + 6 - 4))
            layer.alpha_composite(pt, (10 + (cw - pt.width) // 2, 10 + 40))
        else:
            ld.rounded_rectangle((10, 10, 10 + cw, 10 + ch_), 34, fill=(255, 255, 255, 90), outline=(255, 255, 255, 200), width=5)
            lt = A.chip_text(lem, 30, (255, 255, 255, 210)); qt = A.chip_text("?", 56, (255, 255, 255, 255))
            layer.alpha_composite(lt, (10 + (cw - lt.width) // 2, 8 + 6 - 4))
            layer.alpha_composite(qt, (10 + (cw - qt.width) // 2, 10 + 36))
        paste(img, layer, cx, cy, scale=1 + pulse)

    # --- 歌詞舞台
    cur = {'en': None, 'zh': None, 'big': None}
    for i, (s, e, kind, en, zh, tg) in enumerate(LINES):
        if s <= t:
            if kind == 'big':
                cur['big'] = i
                if zh: cur['zh'] = i
            else:
                cur[kind] = i
    # 大字卡存在時,英文槽讓位
    bigi = cur['big']
    show_big = bigi is not None and t < LINES[bigi][1] + 0.05
    # 英文槽
    ei = cur['en']
    if ei is not None and not show_big:
        s, e = LINES[ei][0], LINES[ei][1]
        ago = t - e
        if ago < 2.7:
            draw_slot(img, ei, t, 1175)
    if show_big:
        s, e, kind, en, zh, tg = LINES[bigi]
        col = VERBS[tg[0]][2]
        card = big_card(en, col)
        a = t - s
        sc_ = 0.5 + 0.5 * back(a / 0.3) if a < 0.3 else 1.0
        wob = 2.2 * math.sin(a * 11) * max(0, 1 - a / 0.8)
        paste(img, card, W / 2, 1160, scale=sc_ * (1 + 0.03 * bass), rot=wob, alpha=min(1.0, a / 0.08 + 0.4))
    zi = cur['zh']
    if zi is not None:
        e = LINES[zi][1]
        if t - e < 2.7:
            draw_slot(img, zi, t, 1385 if (show_big or cur['en'] is not None) else 1260)

    # --- 底部追蹤膠囊
    if t < END_CARD_T:
        pill = text_img(A.pill_text, font(ZH, 44), NAVY, stroke=(255, 255, 255, 0), sw=0, pad=0)
        pw, ph = pill.width + 150, 92
        lay = Image.new('RGBA', (pw + 40, ph + 40), (0, 0, 0, 0))
        sh = Image.new('RGBA', lay.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((20, 28, 20 + pw, 28 + ph), 46, fill=(10, 25, 70, 110))
        lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(7)))
        ImageDraw.Draw(lay).rounded_rectangle((20, 20, 20 + pw, 20 + ph), 46, fill=(255, 255, 255, 238))
        lay.alpha_composite(emoji("❤️", 54), (20 + 30, 20 + (ph - 54) // 2))
        lay.alpha_composite(pill, (20 + 100, 20 + (ph - pill.height) // 2))
        paste(img, lay, W / 2, 1545, scale=1 + 0.025 * math.sin(t * 5))

    # --- 煙火
    for bi, t0 in enumerate(BURSTS):
        dt = t - t0
        if 0 <= dt < 1.8:
            ox, oy = (W / 2, 1000) if bi != 4 else (W / 2, 900)
            for vx, vy, colr, sz, ph in A.conf[bi]:
                x = ox + vx * dt * 0.9; y = oy + vy * dt * 0.9 + 0.5 * 1500 * dt * dt
                s_ = sz * (1 - smooth((dt - 1.0) / 0.8))
                if s_ < 1: continue
                a = ph + dt * 9
                pts = [(x + math.cos(a + q * 1.5708) * s_, y + math.sin(a + q * 1.5708) * s_ * 0.55) for q in range(4)]
                d.polygon(pts, fill=colr + (255,))

    # --- 片尾 CTA
    if t >= END_CARD_T:
        draw_end_card(img, t - END_CARD_T, bass)
    # --- 開場閃白
    if t < 0.25:
        lay = Image.new('RGBA', (W, H), (255, 255, 255, int(255 * (1 - t / 0.25) * 0.35)))
        img.alpha_composite(lay)
    return img.convert('RGB')

def draw_slot(img, i, t, cy):
    if t >= END_CARD_T: return
    s, e, kind, en, zh, tg = LINES[i]
    g = gfx_for(i)
    if g is None: return
    active = t < e + 0.12
    p = clamp((t - s) / max(0.2, (e - s) - 0.1))
    a = t - s
    if active:
        sc = 0.6 + 0.4 * back(a / 0.28) if a < 0.28 else 1.0
        im = g.frame(p)
        paste(img, im, W / 2, cy, scale=sc, alpha=clamp(a / 0.07 + 0.3))
    else:
        fade = 1 - smooth((t - e - 1.2) / 1.4)
        paste(img, g.full, W / 2, cy, scale=0.93, alpha=0.62 * fade)

def draw_end_card(img, a, bass):
    A = ASSETS
    k = back(a / 0.55)
    panel_w, panel_h = 960, 800
    lay = Image.new('RGBA', (panel_w + 80, panel_h + 80), (0, 0, 0, 0))
    sh = Image.new('RGBA', lay.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((40, 54, 40 + panel_w, 54 + panel_h), 70, fill=(10, 25, 70, 130))
    lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(12)))
    ImageDraw.Draw(lay).rounded_rectangle((40, 40, 40 + panel_w, 40 + panel_h), 70, fill=(255, 255, 255, 255))
    def put(im, y):
        lay.alpha_composite(im, (40 + (panel_w - im.width) // 2, 40 + y - im.height // 2))
    put(text_img(fw("喜歡這首歌嗎?追蹤粉絲頁" if CFG['page_name'] else "喜歡這首歌嗎?"), font(ZH, 70 if CFG['page_name'] else 78), NAVY, stroke=(255, 255, 255, 0), sw=0, pad=4), 100)
    pg = CFG['page_name']
    head = pg if pg else "追蹤我的粉絲頁"
    for sz in range(120, 60, -4):
        if font(ZH, sz).getlength(head) < panel_w - 150: break
    put(text_img(head, font(ZH, sz), (255, 120, 90, 255), stroke=NAVY, sw=10, pad=14), 250)
    put(text_img(fw(CFG['slogan']), font(ZH, 54), NAVY, stroke=(255, 255, 255, 0), sw=0, pad=4), 390)
    # 三顆按鈕
    labels = [("👍", "按讚", (70, 150, 235)), ("❤️", "追蹤", (255, 94, 91)), ("🔗", "分享", (30, 190, 175))]
    bwid, bg = 270, 30
    bx0 = 40 + (panel_w - (3 * bwid + 2 * bg)) // 2
    for j, (em, lb, col) in enumerate(labels):
        ph = (a * 1.6 - j * 0.33) % 1.0
        sc = 1 + 0.1 * max(0, math.sin(ph * math.pi)) ** 2
        b = Image.new('RGBA', (bwid + 30, 215), (0, 0, 0, 0))
        ImageDraw.Draw(b).rounded_rectangle((15, 15, 15 + bwid, 15 + 182), 46, fill=col + (255,), outline=NAVY, width=6)
        b.alpha_composite(emoji(em, 72), (15 + (bwid - 72) // 2, 26))
        tt = text_img(lb, font(ZH, 44), (255, 255, 255, 255), sw=6, pad=6)
        b.alpha_composite(tt, (15 + (bwid - tt.width) // 2, 112))
        b = b.resize((int(b.width * sc), int(b.height * sc)), Image.BILINEAR)
        cx = bx0 + j * (bwid + bg) + bwid // 2
        lay.alpha_composite(b, (cx - b.width // 2 + 0, 40 + 560 - b.height // 2))
    put(text_img(fw("留言告訴我\uff1a你最愛哪個動詞?"), font(ZH, 46), (90, 100, 130, 255), stroke=(255, 255, 255, 0), sw=0, pad=4), 722)
    paste(img, lay, W / 2, 1020, scale=0.6 + 0.4 * k + 0.012 * bass, alpha=clamp(a / 0.15))


# ---------------------------------------------------------------- 主程式
def prep():
    global ASSETS, FEAT
    out = os.path.join(HERE, 'out'); os.makedirs(out, exist_ok=True)
    song = os.path.join(HERE, 'song.mp3')
    if not os.path.exists(os.path.join(out, 'song16k.wav')):
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', song, '-ac', '1', '-ar', '16000', os.path.join(out, 'song16k.wav')], check=True)
    if not os.path.exists(os.path.join(out, 'cover.jpg')):
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', song, '-an', '-vcodec', 'copy', os.path.join(out, 'cover.jpg')], check=True)
    ASSETS = Assets()
    FEAT = load_audio_features()

def worker(args):
    a, b, path = args
    prep()
    p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17',
                          '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for fi in range(a, b):
        p.stdin.write(render_frame(fi).tobytes())
    p.stdin.close(); p.wait()
    return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills'); ap.add_argument('--render', action='store_true')
    ap.add_argument('--page-name', default=''); ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    CFG['page_name'] = a.page_name
    if a.stills:
        prep()
        os.makedirs(os.path.join(HERE, 'out', 'stills'), exist_ok=True)
        for ts in a.stills.split(','):
            fi = int(float(ts) * FPS)
            render_frame(fi).save(os.path.join(HERE, 'out', 'stills', f'f_{float(ts):06.2f}.png'))
        return
    if a.render:
        import multiprocessing as mp
        n = int(TOTAL * FPS); chunk = math.ceil(n / (a.jobs * 3))
        segs = [(s, min(n, s + chunk), os.path.join(HERE, 'out', f'seg_{i:02d}.mp4')) for i, s in enumerate(range(0, n, chunk))]
        # worker 需要看到 --page-name,透過 fork 繼承 CFG
        with mp.get_context('fork').Pool(a.jobs) as pool:
            for r in pool.imap(worker, segs):
                print('done', r, flush=True)
        lst = os.path.join(HERE, 'out', 'list.txt')
        open(lst, 'w').write(''.join(f"file '{p}'\n" for _, _, p in segs))
        final = os.path.join(HERE, 'out', 'beach_day_mv.mp4')
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst,
                        '-i', os.path.join(HERE, 'song.mp3'), '-map', '0:v', '-map', '1:a:0', '-c:v', 'copy',
                        '-c:a', 'aac', '-b:a', '192k', '-af', f'afade=t=out:st={AUDIO_DUR - 0.9}:d=0.9,apad=whole_dur={TOTAL}',
                        '-t', str(TOTAL), '-movflags', '+faststart', final], check=True)
        print('OK', final)

if __name__ == '__main__':
    main()
