"""Tileable, thread-scale duck canvas. PNG channels are authored in their delivery space."""
import struct
import zlib
import numpy as np


def png(path, pixels):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    h, w = pixels.shape[:2]
    color = 0 if pixels.ndim == 2 else 2
    header = struct.pack(">IIBBBBB", w, h, 8, color, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
                     chunk(b"IDAT", zlib.compress(b"".join(b"\0"+row.tobytes() for row in pixels), 5)) +
                     chunk(b"IEND", b""))


def generate(out):
    n = 2048
    y, x = np.indices((n, n), dtype=np.float32)
    rng = np.random.default_rng(731)
    def field(k):
        g = rng.uniform(-1, 1, (k, k)).astype("f")
        u, v = x*k/n, y*k/n
        i, j = u.astype(int), v.astype(int)
        a, b = u-i, v-j
        a, b = a*a*(3-2*a), b*b*(3-2*b)
        return ((1-b)*((1-a)*g[j,i]+a*g[j,(i+1)%k]) +
                b*((1-a)*g[(j+1)%k,i]+a*g[(j+1)%k,(i+1)%k])).astype("f")
    stain, chafe, lint = field(6), field(22), field(96)
    warp, weft = x*192/n + .12*lint, y*176/n + .1*field(56)
    # Paired warp ends cross alternating picks. A softer floating weft sits on top every second pick.
    pw, pf = np.cos(2*np.pi*warp), np.cos(2*np.pi*weft)
    over = .5+.48*np.cos(np.pi*warp/2)*np.cos(np.pi*weft)
    grain = rng.normal(0, .09, (n,n)).astype("f")
    h = over*pw+(1-over)*pf + .16*lint + .20*grain
    salt = np.maximum(0, chafe+.30*stain-.84) * .25
    dye = 1 + .020*stain+.014*chafe+.052*h+.014*lint
    # Reserve the last eighth of the atlas for the physically modelled felled stitch panels.
    # Twin rows contain recessed needle holes, slightly uneven raised thread and a rolled hem.
    band=(y>=1792)
    centre=(y-1792)%64-32 + 1.4*np.sin(2*np.pi*x/128)
    spacing=.5+.5*np.cos(2*np.pi*x/32)
    twin=np.exp(-((np.abs(centre)-9)/2.6)**2)
    stitch=band*twin*spacing**.36
    hole=band*twin*(1-spacing)**8
    hem=band*np.exp(-(centre/13)**2)
    h+=2.25*stitch-1.65*hole+.85*hem
    dye+=.12*stitch-.20*hole-.065*hem
    bc = np.stack([base*dye+salt*fade for base,fade in [(151,21),(118,25),(69,28)]], -1)
    # Image rows increase in DirectX +V; the surface normal opposes the height gradient.
    dx = (np.roll(h,-1,1)-np.roll(h,1,1))*.33
    dy = (np.roll(h,-1,0)-np.roll(h,1,0))*.33
    norm = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    norm /= np.linalg.norm(norm,axis=2,keepdims=True)
    rough = np.clip(.873+.047*stain+.023*h-.035*salt-.035*hem,.80,.94)
    for suffix, values in [('BC',bc),('N',(norm*.5+.5)*255),('R',np.clip(rough*255,204,239))]:
        png(out/f"T_Jacket_Canvas_{suffix}.png",np.clip(values,0,255).round().astype("uint8"))
