"""Aseprite(.aseprite) 파일을 PNG로 풀어 내는 작은 도구 (Aseprite 프로그램 없이).

    python tools/aseprite_export.py assets/source/taxi_drive.aseprite 출력폴더
→ frame0.png… 와 가로로 이어 붙인 sheet.png 를 만든다. 팀이 Aseprite로 그린 애니메이션을 게임에 넣을 때 씀.
읽는 것: 헤더 → 프레임 → 청크(레이어 0x2004, 셀 0x2005: zlib 압축 픽셀, 팔레트 0x2019). 숨긴 레이어는 뺀다.
"""
import struct, sys, zlib
from PIL import Image

def read(path):
    b = open(path, "rb").read()
    size, magic, nframes, W, H, depth = struct.unpack_from("<IHHHHH", b, 0)
    assert magic == 0xA5E0, hex(magic)
    trans_idx = b[28]
    off = 128
    layers, frames, palette = [], [], {}
    for fi in range(nframes):
        fsize, fmagic, old_n, dur = struct.unpack_from("<IHHH", b, off)
        new_n = struct.unpack_from("<I", b, off + 12)[0]
        n = new_n or old_n
        p = off + 16
        cels = []
        for _ in range(n):
            csize, ctype = struct.unpack_from("<IH", b, p)
            d = p + 6
            if ctype == 0x2004:
                flags, ltype, child, _, _, blend, opacity = struct.unpack_from("<HHHHHHB", b, d)
                nl = struct.unpack_from("<H", b, d + 16)[0]
                name = b[d + 18:d + 18 + nl].decode("utf-8", "replace")
                layers.append(dict(name=name, flags=flags, type=ltype, child=child, opacity=opacity, blend=blend))
            elif ctype == 0x2005:
                li, x, y, op, ct, z = struct.unpack_from("<HhhBHh", b, d)
                q = d + 16
                if ct in (0, 2):
                    w, h = struct.unpack_from("<HH", b, q)
                    raw = b[q + 4:p + csize]
                    if ct == 2:
                        raw = zlib.decompress(raw)
                    cels.append(dict(layer=li, x=x, y=y, opacity=op, w=w, h=h, data=raw, z=z))
                elif ct == 1:
                    link = struct.unpack_from("<H", b, q)[0]
                    cels.append(dict(layer=li, x=x, y=y, opacity=op, link=link, z=z))
            elif ctype == 0x2019:
                count, first, last = struct.unpack_from("<III", b, d)
                q = d + 20
                for i in range(first, last + 1):
                    flags = struct.unpack_from("<H", b, q)[0]
                    r, g, bl, a = b[q + 2:q + 6]
                    palette[i] = (r, g, bl, a)
                    q += 6
                    if flags & 1:
                        nl = struct.unpack_from("<H", b, q)[0]
                        q += 2 + nl
            elif ctype == 0x0004 and not palette:
                packets = struct.unpack_from("<H", b, d)[0]
                q = d + 2; idx = 0
                for _ in range(packets):
                    skip, nc = b[q], b[q + 1]; q += 2
                    idx += skip
                    nc = nc or 256
                    for _ in range(nc):
                        palette[idx] = (b[q], b[q + 1], b[q + 2], 255); q += 3; idx += 1
            p += csize
        frames.append(dict(duration=dur, cels=cels))
        off += fsize
    return dict(W=W, H=H, depth=depth, trans=trans_idx, layers=layers, frames=frames, palette=palette)

def cel_image(doc, cel, frames):
    if "link" in cel:
        src = next(c for c in frames[cel["link"]]["cels"] if c["layer"] == cel["layer"])
        cel = dict(src, x=cel["x"], y=cel["y"])
    w, h, raw, depth = cel["w"], cel["h"], cel["data"], doc["depth"]
    im = Image.new("RGBA", (w, h))
    px = im.load()
    if depth == 32:
        im = Image.frombytes("RGBA", (w, h), raw)
    elif depth == 16:
        for i in range(w * h):
            v, a = raw[i * 2], raw[i * 2 + 1]
            px[i % w, i // w] = (v, v, v, a)
    else:
        pal = doc["palette"]
        for i in range(w * h):
            c = raw[i]
            px[i % w, i // w] = (0, 0, 0, 0) if c == doc["trans"] else pal.get(c, (255, 0, 255, 255))
    return im, cel["x"], cel["y"]

def flatten(doc, fi):
    out = Image.new("RGBA", (doc["W"], doc["H"]), (0, 0, 0, 0))
    fr = doc["frames"]
    for cel in sorted(fr[fi]["cels"], key=lambda c: (c["layer"], c.get("z", 0))):
        L = doc["layers"][cel["layer"]]
        if not (L["flags"] & 1):      # 숨긴 레이어는 빼기
            continue
        im, x, y = cel_image(doc, cel, fr)
        if cel["opacity"] < 255 or L["opacity"] < 255:
            a = im.getchannel("A").point(lambda v: v * cel["opacity"] * L["opacity"] // (255 * 255))
            im.putalpha(a)
        out.alpha_composite(im, (x, y))
    return out

if __name__ == "__main__":
    doc = read(sys.argv[1])
    print("size", doc["W"], doc["H"], "depth", doc["depth"], "frames", len(doc["frames"]), "trans", doc["trans"])
    for i, L in enumerate(doc["layers"]):
        print("layer", i, L)
    for i, f in enumerate(doc["frames"]):
        print("frame", i, "dur", f["duration"], [(c["layer"], c["x"], c["y"], c.get("w"), c.get("h"), "link" if "link" in c else "") for c in f["cels"]])
    outdir = sys.argv[2]
    imgs = [flatten(doc, i) for i in range(len(doc["frames"]))]
    for i, im in enumerate(imgs):
        im.save(f"{outdir}/frame{i}.png")
    sheet = Image.new("RGBA", (doc["W"] * len(imgs), doc["H"]))
    for i, im in enumerate(imgs):
        sheet.paste(im, (i * doc["W"], 0))
    sheet.save(f"{outdir}/sheet.png")
    big = Image.new("RGBA", (sheet.width * 4, sheet.height * 4 + 0), (60, 60, 70, 255))
    big.alpha_composite(sheet.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST))
    big.save(f"{outdir}/sheet_big.png")
