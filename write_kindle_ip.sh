#!/bin/bash
IP=$(ipconfig getifaddr en0 2>/dev/null)
[ -z "$IP" ] && IP=$(ifconfig 2>/dev/null | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}' | head -1)
V=/Volumes/Kindle
if [ ! -d "$V" ]; then echo "❌ Kindle未挂载(请插USB进U盘模式)"; exit 1; fi
echo "$IP" > "$V/ccd_macip"
sync
echo "✅ 已把 Mac IP [$IP] 写给 Kindle"
diskutil eject "$V" >/dev/null 2>&1 && echo "✅ 已弹出,Kindle 将回到看板模式"
