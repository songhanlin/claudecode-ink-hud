import sys
from PIL import Image
# 用法: convert.py in.png out.raw [rot]
src, dst = sys.argv[1], sys.argv[2]
rot = int(sys.argv[3]) if len(sys.argv) > 3 else 0
W, H, STRIDE = 1072, 1448, 1088
img = Image.open(src).convert("L")
if rot: img = img.rotate(rot, expand=True)
img = img.resize((W, H))
data = img.tobytes()  # W*H 字节, 行主序
pad = bytes(STRIDE - W)
out = bytearray()
for r in range(H):
    out += data[r*W:(r+1)*W] + pad
open(dst, "wb").write(out)
print(f"wrote {len(out)} bytes ({W}x{H} stride{STRIDE} rot{rot})")
