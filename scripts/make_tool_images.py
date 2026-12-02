"""
Draw the GUI06 tool images: mouse cursors as Windows ``.cur`` files and button icons as PNG.
GUI06 のツールの画像を描く。マウスカーソルは Windows の ``.cur`` ファイル、ボタンの
アイコンは PNG として書き出す。

Each image is drawn white with a black outline, so it stays visible over a
dark or a bright image, at four times its size and then reduced, which smooths
its edges. A tool's button icon is its cursor reduced, so the button and the
pointer over the image look alike; the pencil and the eraser have no cursor
(GUI06 outlines the brush instead) and are drawn as icons only. Each icon also
gets a faded copy for the disabled button. The files are written to
``assets/tools/`` and committed, so the program needs no drawing code at run
time; run this script again after changing a design.
各画像は、暗い画像の上でも明るい画像の上でも見えるよう、白地に黒の縁取りで描く。
4 倍の大きさで描いてから縮小し、縁を滑らかにする。ツールのボタンのアイコンは、
そのカーソルを縮小したもので、ボタンと画像の上のポインタが同じ絵に見えるように
する。鉛筆と消しゴムにはカーソルが無い（GUI06 は代わりにブラシの輪郭を描く）ので、
アイコンだけを描く。各アイコンには、無効なボタン用の薄い版も作る。ファイルは
``assets/tools/`` に書き出してコミットするので、プログラムは実行時に描画の
コードを要しない。デザインを変えたら、このスクリプトを実行し直す。

Usage::

    .venv\\Scripts\\python.exe scripts\\make_tool_images.py [--preview PATH]

``--preview`` also writes a PNG showing every cursor enlarged on a dark and a
bright background, and every icon at its size, for checking the designs by eye.
``--preview`` を付けると、各カーソルを拡大して暗い背景と明るい背景に並べ、各アイコンを
実寸で並べた PNG も書き出す。デザインを目で確かめるためのもの。
"""
import argparse
import struct
from pathlib import Path
from typing import Callable, Dict, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJECT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_DIR / "assets" / "tools"

SIZE = 32
SCALE = 4
# Side of a button icon in screen pixels, and the opacity of its disabled copy.
# ボタンのアイコンの一辺（画面ピクセル）と、無効なボタン用の版の不透明度。
ICON_SIZE = 22
DISABLED_OPACITY = 0.35
# Width of the black outline around every white stroke, in cursor pixels.
# 白い線のまわりの黒い縁取りの幅（カーソルの画素）。
OUTLINE_PX = 1.5


def _canvas() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    """
    Return a blank single-channel drawing at the enlarged size.
    拡大した大きさの、空の 1 チャンネルの描画面を返す。
    """
    image = Image.new("L", (SIZE * SCALE, SIZE * SCALE), 0)
    return image, ImageDraw.Draw(image)


def _s(value: float) -> float:
    """
    Convert a cursor-pixel coordinate to the enlarged drawing.
    カーソルの画素の座標を、拡大した描画面の座標に変える。
    """
    return value * SCALE


def _line(draw: ImageDraw.ImageDraw, points, width: float) -> None:
    """
    Draw a polyline with round ends, in cursor pixels.
    端の丸い折れ線を描く（カーソルの画素単位）。
    """
    scaled = [(_s(x), _s(y)) for x, y in points]
    draw.line(scaled, fill=255, width=int(round(_s(width))), joint="curve")
    radius = _s(width) / 2.0
    for x, y in (scaled[0], scaled[-1]):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)


def _compose(white: Image.Image, black: Image.Image = None) -> Image.Image:
    """
    Turn a white shape into an RGBA cursor with a black outline.
    白い形を、黒い縁取りを付けた RGBA のカーソルにする。

    Parameters
    ----------
    white
        Enlarged single-channel drawing of what is shown white.
        白く表示する部分の、拡大した 1 チャンネルの描画。
    black
        Optional drawing of extra black strokes laid over the white.
        白の上に重ねる黒い線の描画（任意）。
    """
    outline = white.filter(ImageFilter.MaxFilter(int(round(_s(OUTLINE_PX) * 2)) | 1))
    rgba = np.zeros((SIZE * SCALE, SIZE * SCALE, 4), dtype=np.float32)
    outer = np.asarray(outline, dtype=np.float32) / 255.0
    inner = np.asarray(white, dtype=np.float32) / 255.0
    if black is not None:
        inner = inner * (1.0 - np.asarray(black, dtype=np.float32) / 255.0)
    # Black everywhere the outline reaches, white where the shape is.
    # 縁取りが届く所はすべて黒、形のある所は白。
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = inner * 255.0
    rgba[..., 3] = outer * 255.0
    image = Image.fromarray(rgba.astype(np.uint8), "RGBA")
    return image.resize((SIZE, SIZE), Image.LANCZOS)


def draw_pan(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    An open hand, for moving the view.
    表示を動かすための、開いた手。
    """
    white, draw = _canvas()
    # Palm, four fingers and the thumb, as one white shape.
    # 手のひら、4 本の指、親指を、1 つの白い形として描く。
    draw.rounded_rectangle((_s(9), _s(14), _s(24), _s(27)), radius=_s(4), fill=255)
    for x, top in ((10.5, 6), (14.5, 4), (18.5, 5), (22.5, 8)):
        _line(draw, [(x, top + 1), (x, 16)], 3.2)
    _line(draw, [(5, 14), (10, 21)], 3.4)
    black, ink = _canvas()
    # Thin black gaps between the fingers.
    # 指の間の細い黒いすき間。
    for x in (12.5, 16.5, 20.5):
        _line(ink, [(x, 9), (x, 15)], 0.6)
    return _compose(white, black), (16, 16)


def draw_zoom(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    A magnifying glass with a plus sign, for zooming.
    拡大・縮小のための、プラス記号の入った虫眼鏡。
    """
    white, draw = _canvas()
    center, radius = 12.0, 8.0
    draw.ellipse((_s(center - radius), _s(center - radius),
                  _s(center + radius), _s(center + radius)), fill=255)
    _line(draw, [(18, 18), (28, 28)], 4.0)
    black, ink = _canvas()
    inner = radius - 2.2
    ink.ellipse((_s(center - inner), _s(center - inner),
                 _s(center + inner), _s(center + inner)), outline=255,
                width=int(_s(1.0)))
    _line(ink, [(center - 3.5, center), (center + 3.5, center)], 1.4)
    _line(ink, [(center, center - 3.5), (center, center + 3.5)], 1.4)
    return _compose(white, black), (12, 12)


def _crosshair(draw: ImageDraw.ImageDraw, center: float, scale: float = 1.0) -> None:
    """
    Draw a crosshair with an open center, whose middle is the hot spot.
    中心の空いた十字を描く。その中心がホットスポットである。
    """
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        _line(draw, [(center + 2.5 * scale * dx, center + 2.5 * scale * dy),
                     (center + 8.0 * scale * dx, center + 8.0 * scale * dy)], 1.6)


def _badge(symbol: Callable[[ImageDraw.ImageDraw, float, float, float], None],
           icon: bool):
    """
    Draw the crosshair with a round badge holding a symbol at its lower right.
    十字と、その右下に記号を入れた丸いバッジを描く。

    For a button icon the crosshair is smaller and the badge larger, so the
    symbol stays legible once the image is reduced to the icon size.
    ボタンのアイコンでは十字を小さく、バッジを大きく描く。画像をアイコンの大きさに
    縮小しても、記号が読めるようにするためである。
    """
    white, draw = _canvas()
    if icon:
        center, cross_scale, bx, by, radius, scale = 8.0, 0.8, 19.5, 19.5, 11.0, 1.55
    else:
        center, cross_scale, bx, by, radius, scale = 10.0, 1.0, 23.0, 23.0, 7.0, 1.0
    _crosshair(draw, center, cross_scale)
    draw.ellipse((_s(bx - radius), _s(by - radius), _s(bx + radius), _s(by + radius)),
                 fill=255)
    black, ink = _canvas()
    symbol(ink, bx, by, scale)
    return _compose(white, black), (int(center), int(center))


def draw_add_kink(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    Crosshair with a plus sign, for adding a kink.
    キンクを追加するための、プラス記号付きの十字。
    """
    def plus(ink, x, y, k):
        _line(ink, [(x - 3.5 * k, y), (x + 3.5 * k, y)], 1.6 * k)
        _line(ink, [(x, y - 3.5 * k), (x, y + 3.5 * k)], 1.6 * k)
    return _badge(plus, icon)


def draw_erase_kink(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    Crosshair with a cross, for erasing a kink.
    キンクを消すための、バツ印付きの十字。
    """
    def cross(ink, x, y, k):
        _line(ink, [(x - 2.8 * k, y - 2.8 * k), (x + 2.8 * k, y + 2.8 * k)], 1.6 * k)
        _line(ink, [(x - 2.8 * k, y + 2.8 * k), (x + 2.8 * k, y - 2.8 * k)], 1.6 * k)
    return _badge(cross, icon)


def draw_move_kink(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    Crosshair with a double arrow, for moving a kink along its fiber.
    キンクを繊維に沿って動かすための、両向きの矢印付きの十字。
    """
    def arrows(ink, x, y, k):
        _line(ink, [(x - 4.0 * k, y), (x + 4.0 * k, y)], 1.4 * k)
        _line(ink, [(x - 1.8 * k, y - 2.2 * k), (x - 4.0 * k, y),
                    (x - 1.8 * k, y + 2.2 * k)], 1.4 * k)
        _line(ink, [(x + 1.8 * k, y - 2.2 * k), (x + 4.0 * k, y),
                    (x + 1.8 * k, y + 2.2 * k)], 1.4 * k)
    return _badge(arrows, icon)


def draw_edit_kink(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    Crosshair with an angle sign, for setting the angle of a kink.
    キンクの角度を決めるための、角の記号付きの十字。
    """
    def angle(ink, x, y, k):
        _line(ink, [(x + 3.5 * k, y - 3.5 * k), (x - 3.2 * k, y + 3.0 * k),
                    (x + 4.0 * k, y + 3.0 * k)], 1.4 * k)
    return _badge(angle, icon)


def draw_pencil(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    A pencil pointing to the lower left, for setting pixels.
    画素を立てるための、左下を向いた鉛筆。
    """
    white, draw = _canvas()
    # The body is a thick stroke from the eraser end to where the point begins.
    # 胴体は、消しゴムの端から先端の始まりまでの太い線。
    _line(draw, [(25.0, 7.0), (11.0, 21.0)], 7.0)
    draw.polygon([(_s(8.6), _s(18.6)), (_s(13.4), _s(23.4)), (_s(4.0), _s(28.0))],
                 fill=255)
    black, ink = _canvas()
    # The band behind the eraser end and the line where the point begins.
    # 消しゴムの端の手前の帯と、先端の始まりの線。
    _line(ink, [(20.0, 7.6), (24.4, 12.0)], 1.2)
    _line(ink, [(9.0, 17.6), (14.4, 23.0)], 1.0)
    _line(ink, [(5.8, 26.2), (6.8, 25.2)], 2.0)
    return _compose(white, black), (4, 28)


def draw_eraser(icon: bool = False) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    A tilted eraser block, for clearing pixels.
    画素を消すための、傾いた消しゴム。
    """
    white, draw = _canvas()
    corners = [(12.0, 27.0), (4.0, 19.0), (18.0, 5.0), (26.0, 13.0)]
    draw.polygon([(_s(x), _s(y)) for x, y in corners], fill=255)
    black, ink = _canvas()
    # The line between the rubber and the sleeve.
    # ゴムとスリーブの境目の線。
    _line(ink, [(8.5, 14.5), (16.5, 22.5)], 1.2)
    return _compose(white, black), (8, 23)


CURSORS: Dict[str, Callable[..., Tuple[Image.Image, Tuple[int, int]]]] = {
    "pan": draw_pan,
    "zoom": draw_zoom,
    "add_kink": draw_add_kink,
    "erase_kink": draw_erase_kink,
    "move_kink": draw_move_kink,
    "edit_kink": draw_edit_kink,
}
# Tools drawn as a button icon only.
# ボタンのアイコンだけを描くツール。
ICON_ONLY: Dict[str, Callable[..., Tuple[Image.Image, Tuple[int, int]]]] = {
    "pencil": draw_pencil,
    "eraser": draw_eraser,
}


def icon_images(image: Image.Image) -> Tuple[Image.Image, Image.Image]:
    """
    Reduce a tool image to a button icon and its faded copy for a disabled button.
    ツールの画像を、ボタンのアイコンと、無効なボタン用の薄い版に縮小する。
    """
    icon = image.resize((ICON_SIZE, ICON_SIZE), Image.LANCZOS)
    faded = np.asarray(icon, dtype=np.float32).copy()
    faded[..., 3] *= DISABLED_OPACITY
    return icon, Image.fromarray(faded.astype(np.uint8), "RGBA")


def cur_bytes(image: Image.Image, hotspot: Tuple[int, int]) -> bytes:
    """
    Encode a 32-bit RGBA image as a Windows ``.cur`` file.
    32 ビット RGBA の画像を、Windows の ``.cur`` ファイルに符号化する。

    Notes
    -----
    A ``.cur`` file is an ``.ico`` file of type 2 whose directory entry holds
    the hot spot in place of the color planes and bit count. The image is a
    BMP without its file header: the height is doubled to cover the AND mask,
    the BGRA rows run from the bottom up, and the 1-bit AND mask follows,
    set where the cursor is transparent.
    ``.cur`` ファイルは種類 2 の ``.ico`` ファイルで、ディレクトリ項目の色平面と
    ビット数の位置にホットスポットを持つ。画像はファイルヘッダーの無い BMP で、
    高さは AND マスクの分だけ 2 倍にし、BGRA の行は下から上へ並べ、そのあとに
    カーソルが透明な所で立つ 1 ビットの AND マスクが続く。
    """
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    height, width = rgba.shape[:2]
    bgra = rgba[::-1, :, [2, 1, 0, 3]].tobytes()
    row_bytes = ((width + 31) // 32) * 4
    mask = bytearray()
    for row in rgba[::-1]:
        bits = np.packbits(row[:, 3] == 0)
        mask += bits.tobytes() + bytes(row_bytes - len(bits))
    header = struct.pack("<IiiHHIIiiII", 40, width, height * 2, 1, 32, 0,
                         len(bgra) + len(mask), 0, 0, 0, 0)
    data = header + bgra + bytes(mask)
    directory = struct.pack("<HHH", 0, 2, 1)
    entry = struct.pack("<BBBBHHII", width % 256, height % 256, 0, 0,
                        hotspot[0], hotspot[1], len(data), 6 + 16)
    return directory + entry + data


def write_preview(images: Dict[str, Image.Image], icons, path: Path) -> None:
    """
    Write every image enlarged on a dark and a bright background, and its icons.
    各画像を拡大して暗い背景と明るい背景に並べ、そのアイコンも並べて書き出す。

    The third row shows each icon and its disabled copy at their size on the
    color of a button.
    3 段目には、各アイコンとその無効な版を、ボタンの色の上に実寸で並べる。
    """
    zoom = 4
    cell = SIZE * zoom + 8
    sheet = Image.new("RGB", (cell * len(images), cell * 2 + ICON_SIZE * 2 + 16),
                      (220, 218, 213))
    for column, image in enumerate(images.values()):
        big = image.resize((SIZE * zoom, SIZE * zoom), Image.NEAREST)
        for row, color in enumerate(((40, 40, 40), (250, 230, 160))):
            background = Image.new("RGB", (cell, cell), color)
            background.paste(big, (4, 4), big)
            sheet.paste(background, (column * cell, row * cell))
        icon, faded = icons[column]
        sheet.paste(icon, (column * cell + 8, cell * 2 + 8), icon)
        sheet.paste(faded, (column * cell + 16 + ICON_SIZE, cell * 2 + 8), faded)
    sheet.save(path)


def main() -> None:
    """
    Write every cursor and icon, and the preview when asked.
    すべてのカーソルとアイコンを書き出し、求められればプレビューも書き出す。
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--preview", type=Path, default=None,
                        help="also write a PNG of the images enlarged")
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    images = {}
    written = []
    for name, draw in {**CURSORS, **ICON_ONLY}.items():
        image, hotspot = draw()
        images[name] = image
        if name in CURSORS:
            (OUTPUT_DIR / f"{name}.cur").write_bytes(cur_bytes(image, hotspot))
            written.append(f"{name}.cur")
        icon, faded = icon_images(draw(icon=True)[0])
        icon.save(OUTPUT_DIR / f"{name}.png")
        faded.save(OUTPUT_DIR / f"{name}_disabled.png")
        written += [f"{name}.png", f"{name}_disabled.png"]
    for name in written:
        print(f"wrote {OUTPUT_DIR.relative_to(PROJECT_DIR) / name}")
    if args.preview is not None:
        write_preview(images, [icon_images(draw(icon=True)[0])
                               for draw in {**CURSORS, **ICON_ONLY}.values()],
                      args.preview)
        print(f"wrote {args.preview}")


if __name__ == "__main__":
    main()
