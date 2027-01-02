"""Boots a floppy image in the v86 emulator and reports what came out (0.93.0, decision 0035).

QEMU is the usual way to try an image (`qemu-system-i386 -fda canos.img -serial stdio`), but it cannot be installed
in every environment. v86 is an x86 emulator written for JavaScript (npm), with a real BIOS (SeaBIOS), a floppy
controller, the keyboard controller, the VGA text mode and a serial port. It emulates 32-bit x86 only, which is why
the kernel target is 32-bit (decision 0033). `tools/setup_v86.sh` installs it; set `CAN_V86_DIR` to use another place.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile

from ..errors import CANError

RUNNER = r"""
const fs = require('fs');
const [,, dir, image, seconds, until, keysFile, diskFile] = process.argv;
const NM = dir + '/node_modules/v86/build';
const keys = keysFile && fs.existsSync(keysFile) ? JSON.parse(fs.readFileSync(keysFile, 'utf8')) : [];
import(require('url').pathToFileURL(NM + '/libv86.mjs').href).then(({V86}) => {
  const emu = new V86({
    wasm_path: NM + '/v86.wasm',
    bios: {buffer: fs.readFileSync(dir + '/bios/seabios.bin').buffer},
    vga_bios: {buffer: fs.readFileSync(dir + '/bios/vgabios.bin').buffer},
    ...(process.env.CAN_BOOT_HD ? {hda: {buffer: new Uint8Array(fs.readFileSync(image)).buffer}} : {fda: {buffer: fs.readFileSync(image).buffer}}),
    ...(diskFile && !process.env.CAN_BOOT_HD ? {hda: {buffer: new Uint8Array(fs.readFileSync(diskFile)).buffer}} : {}),
    boot_order: 0x321, autostart: true, memory_size: 32 * 1024 * 1024, vga_memory_size: 2 * 1024 * 1024,
    ...(process.env.CAN_NET ? {net_device: {type: 'ne2k'}} : {}),
  });
  // CAN_NET: a fake network peer (1.6.0, decision 0075): answers ARP requests and ICMP echo requests; CAN_NET=drop swallows echoes.
  const netlog = {tx: 0, arp: 0, echo: 0};
  if (process.env.CAN_NET) {
    const PEER = [0x52, 0x54, 0x00, 0x12, 0x35, 0x02];
    const csum = (b, o, n) => { let s = 0; for (let i = 0; i < n; i += 2) s += (b[o + i] << 8) | (b[o + i + 1] || 0);
                                while (s > 0xFFFF) s = (s & 0xFFFF) + (s >> 16); return (~s) & 0xFFFF; };
    emu.bus.register('net0-send', f => {
      netlog.tx++;
      const t = (f[12] << 8) | f[13];
      let r = null;
      if (t === 0x0806 && f[21] === 1) {
        netlog.arp++;
        r = new Uint8Array(60); r.set(f.slice(6, 12), 0); r.set(PEER, 6); r[12] = 8; r[13] = 6;
        r.set(f.slice(14, 20), 14); r[20] = 0; r[21] = 2; r.set(PEER, 22); r.set(f.slice(38, 42), 28);
        r.set(f.slice(22, 28), 32); r.set(f.slice(28, 32), 38);
      } else if (t === 0x0800 && f[23] === 1 && f[34] === 8 && process.env.CAN_NET !== 'drop') {
        netlog.echo++;
        r = Uint8Array.from(f); r.set(f.slice(6, 12), 0); r.set(PEER, 6); r.set(f.slice(30, 34), 26); r.set(f.slice(26, 30), 30);
        r[34] = 0; r[36] = 0; r[37] = 0; const c = csum(r, 34, f.length - 34 > 40 ? 40 : f.length - 34); r[36] = c >> 8; r[37] = c & 255;
      } else if (t === 0x0800 && f[23] === 17 && (((f[36] << 8) | f[37]) === 53 || ((f[36] << 8) | f[37]) === 67)) {
        const dport = (f[36] << 8) | f[37];
        const udp = (srcMac, dstMac, sip, dip, sp, dp, pl) => {
          const o = new Uint8Array(Math.max(60, 42 + pl.length)); o.set(dstMac, 0); o.set(srcMac, 6); o[12] = 8; o[13] = 0;
          o[14] = 0x45; const tl = 28 + pl.length; o[16] = tl >> 8; o[17] = tl & 255; o[22] = 64; o[23] = 17;
          o.set(sip, 26); o.set(dip, 30); const c = csum(o, 14, 20); o[24] = c >> 8; o[25] = c & 255;
          o[34] = sp >> 8; o[35] = sp & 255; o[36] = dp >> 8; o[37] = dp & 255; const ul = 8 + pl.length; o[38] = ul >> 8; o[39] = ul & 255;
          o.set(pl, 42); return o;
        };
        if (dport === 53) {
          netlog.dns = (netlog.dns || 0) + 1;
          const q = f.slice(42); let e = 12; while (q[e] !== 0) e += q[e] + 1; e += 5;
          const resp = new Uint8Array(e + 16); resp.set(q.slice(0, e), 0); resp[2] = 0x81; resp[3] = 0x80; resp[7] = 1;
          resp.set([0xC0, 0x0C, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4, 93, 184, 216, 34], e);
          r = udp(PEER, f.slice(6, 12), f.slice(30, 34), f.slice(26, 30), 53, (f[34] << 8) | f[35], resp);
        } else {
          let typ = 0; for (let i = 240; i < f.length - 42 && f[42 + i] !== 255; i += 2 + f[43 + i]) if (f[42 + i] === 53) typ = f[44 + i];
          if (typ === 1 || typ === 3) {
            netlog.dhcp = (netlog.dhcp || 0) + 1;
            const b = new Uint8Array(300); b[0] = 2; b[1] = 1; b[2] = 6; b.set(f.slice(46, 50), 4); b[10] = 0x80;
            b.set([10, 0, 2, 77], 16); b.set([10, 0, 2, 2], 20); b.set(f.slice(70, 76), 28); b.set([0x63, 0x82, 0x53, 0x63], 236);
            b.set([53, 1, typ === 1 ? 2 : 5, 54, 4, 10, 0, 2, 2, 1, 4, 255, 255, 255, 0, 3, 4, 10, 0, 2, 2, 6, 4, 10, 0, 2, 3, 51, 4, 0, 1, 0, 0, 255], 240);
            r = udp(PEER, [255, 255, 255, 255, 255, 255], [10, 0, 2, 2], [255, 255, 255, 255], 67, 68, b);
          }
        }
      } else if (t === 0x0800 && f[23] === 6 && ((f[36] << 8) | f[37]) === 80 && process.env.CAN_NET !== 'drop') {
        const tcp = (flags, seq, ack, payload) => {
          const o = new Uint8Array(Math.max(60, 54 + payload.length)); o.set(f.slice(6, 12), 0); o.set(PEER, 6); o[12] = 8; o[13] = 0;
          o[14] = 0x45; const tl = 40 + payload.length; o[16] = tl >> 8; o[17] = tl & 255; o[22] = 64; o[23] = 6;
          o.set(f.slice(30, 34), 26); o.set(f.slice(26, 30), 30); const c = csum(o, 14, 20); o[24] = c >> 8; o[25] = c & 255;
          o[34] = 0; o[35] = 80; o[36] = f[34]; o[37] = f[35];
          o[38] = (seq >>> 24) & 255; o[39] = (seq >>> 16) & 255; o[40] = (seq >>> 8) & 255; o[41] = seq & 255;
          o[42] = (ack >>> 24) & 255; o[43] = (ack >>> 16) & 255; o[44] = (ack >>> 8) & 255; o[45] = ack & 255;
          o[46] = 0x50; o[47] = flags; o[48] = 0x20; o.set(payload, 54); return o;
        };
        const seq = ((f[38] << 24) | (f[39] << 16) | (f[40] << 8) | f[41]) >>> 0;
        const plen = 14 + ((f[16] << 8) | f[17]) - 34 - (f[46] >> 4) * 4;
        if (f[47] & 0x02) { netlog.syn = (netlog.syn || 0) + 1; r = tcp(0x12, 5000, (seq + 1) >>> 0, []); }
        else if (plen > 0) {
          netlog.http = String.fromCharCode(...f.slice(34 + (f[46] >> 4) * 4, 34 + (f[46] >> 4) * 4 + plen));
          const body = Buffer.from('HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r\nmerhaba CAN OS\r\n');
          const ack = (seq + plen) >>> 0;
          setTimeout(() => emu.bus.send('net0-receive', tcp(0x18, 5001, ack, body)), 3);
          setTimeout(() => emu.bus.send('net0-receive', tcp(0x11, 5001 + body.length, ack, [])), 8);
        }
      }
      if (r) setTimeout(() => emu.bus.send('net0-receive', r), 3);
    }, this);
  }
  let out = '', ended = false;
  const started = Date.now();
  emu.add_listener('serial0-output-byte', b => {
    if (b === 4) { ended = true; return; }
    out += String.fromCharCode(b);
  });
  // keys: [[delay_ms_after_boot_marker, text], ...]; each text is typed once `until`-less boot output has appeared
  let step = 0, last = Date.now();
  function screenText() {
    try { return emu.screen_adapter.get_text_screen().join('\n').replace(/[ \t]+$/gm, '').replace(/\n+$/, ''); }
    catch (e) { return ''; }
  }
  function finish(reason) {
    if (diskFile) {
      try {
        emu.v86.cpu.devices.ide.primary.master.buffer.get_buffer(b => { fs.writeFileSync(diskFile, Buffer.from(b)); });
      } catch (e) { console.error('disk read-back failed: ' + e); }
    }
    let frame = null, svga = null, mem = null;
    if (process.env.CAN_MEM) {
      mem = {};
      for (const part of process.env.CAN_MEM.split(',')) {
        const [a, n] = part.split(':').map(x => parseInt(x, 16));
        try { mem[a] = Buffer.from(emu.read_memory(a, n)).toString('base64'); } catch (e) { mem[a] = ''; }
      }
    }
    let svgaFrame = null;
    try {
      const v = emu.v86.cpu.devices.vga; svga = [v.svga_width, v.svga_height, v.svga_bpp, !!v.svga_enabled];
      if (process.env.CAN_FRAME && v.svga_enabled && v.svga_bpp === 8) {
        svgaFrame = {w: v.svga_width, h: v.svga_height, pixels: Buffer.from(v.svga_memory.slice(0, v.svga_width * v.svga_height)).toString('base64'),
                     palette: Array.from(v.vga256_palette.slice(0, 256))};
      }
      if (process.env.CAN_FRAME && v.svga_enabled && v.svga_bpp === 32) {
        svgaFrame = {w: v.svga_width, h: v.svga_height, bpp: 32, pixels: Buffer.from(v.svga_memory.slice(0, v.svga_width * v.svga_height * 4)).toString('base64')};
      }
    } catch (e) {}
    try {
      const vga = emu.v86.cpu.devices.vga;
      if (vga.graphical_mode && vga.screen_width === 320 && vga.screen_height === 200) {
        const m = vga.vga_memory, px = Buffer.alloc(64000);      // chained mode 13h: pixel i lives at plane (i & 3), offset (i & ~3)
        for (let i = 0; i < 64000; i++) px[i] = m[(i & 3) * 65536 + (i & ~3)];
        frame = {pixels: px.toString('base64'), palette: Array.from(vga.vga256_palette.slice(0, 256))};
      }
    } catch (e) { console.error('frame read-back failed: ' + e); }
    fs.writeSync(1, JSON.stringify({serial: Buffer.from(out, 'latin1').toString('utf8'), screen: screenText(), ended, reason,
                                ms: Date.now() - started, frame, svga, svgaFrame, mem, net: netlog}) + '\n');
    process.exit(0);
  }
  const timer = setInterval(() => {
    const now = Date.now();
    if (step < keys.length) {
      const [wait, text, expect] = keys[step];
      const ready = !expect || out.includes(expect) || screenText().includes(expect);
      if (ready && now - last >= wait) {
        if (text.startsWith('\u0002')) {             // mouse: {"d": [dx, dy], "b": [left, middle, right]}; dy > 0 is down
          const m = JSON.parse(text.slice(1));
          if (m.d) emu.bus.send('mouse-delta', [m.d[0], -m.d[1]]);      // the PS/2 packet counts upwards
          if (m.b) emu.bus.send('mouse-click', m.b);
        }
        else if (text.startsWith('\u0001')) { for (const code of JSON.parse(text.slice(1))) emu.keyboard_send_scancodes([code]); }
        else emu.keyboard_send_text(text);
        step++; last = now;
      }
    }
    if (ended && step >= keys.length) { clearInterval(timer); finish('ended'); }
    if (until && step >= keys.length && (out.includes(until) || screenText().includes(until)) && now - last > 300) { clearInterval(timer); finish('matched'); }
    if (now - started > seconds * 1000) { clearInterval(timer); finish('timeout'); }
  }, 25);
});
"""


class EmulatorUnavailable(CANError):
    """The v86 emulator (or node) is not installed."""


def v86_dir():
    candidates = [os.environ.get("CAN_V86_DIR"), os.path.expanduser("~/.cache/can-v86"), "/tmp/w/npmt"]
    for path in candidates:
        if path and os.path.isfile(os.path.join(path, "node_modules", "v86", "build", "libv86.mjs")) \
                and os.path.isfile(os.path.join(path, "bios", "seabios.bin")) \
                and os.path.isfile(os.path.join(path, "bios", "vgabios.bin")):
            return path
    return None


def available() -> bool:
    return shutil.which("node") is not None and v86_dir() is not None


def boot(image: bytes, seconds: float = 20, until: str = "", keys=None, disk: bytes | None = None, net: str = "", frame: bool = False, mem=(), hd: bool = False) -> dict:
    """Boots `image` in v86. Stops when the program says it has ended (byte 0x04 on the serial port), when the
    text `until` shows on the serial output or the screen, or after `seconds`.

    `keys` is a list of steps `(wait_ms, text, expect)`: once `expect` is on the screen or the serial output
    (empty: at once) and `wait_ms` have passed since the previous step, `text` is typed on the emulated keyboard.
    A text starting with "\\x01" followed by a JSON list sends raw scancodes instead.

    `net` ("1" or "drop") attaches an NE2000 card and a fake peer that answers ARP and ICMP echo ("drop": ARP only).

    `mem` is a list of (address, length): the result has "mem" {address: bytes as base64} read from the guest at the end; `read_mem(result, address)` decodes one.

    `hd` (True): the image is attached as the hard disk and booted from there (USB-stick style, 2.4.0).

    `frame` (True): when the screen is a 256-colour VBE mode the result has "svgaFrame": {w, h, pixels (base64), palette}; `svga_png` writes it.

    `disk` (a multiple of 512 bytes) is attached as the first IDE hard disk; the result then has "disk": its bytes
    after the run, so a second boot can start from them.

    A text starting with "\x02" followed by JSON `{"d": [dx, dy], "b": [left, middle, right]}` moves the emulated PS/2
    mouse (dy > 0 is down, as on the screen; at most about 120 per step) and/or sets its buttons. In VGA mode 13h the result has "frame": {"pixels": base64 of the
    64000 pixel bytes, "palette": 256 RGB integers}; `frame_pixels(result)` decodes it and `save_png` writes it.

    Returns {"serial": text, "screen": text, "ended": bool, "reason": ..., "ms": ...}."""
    directory = v86_dir()
    node = shutil.which("node")
    if directory is None or node is None:
        raise EmulatorUnavailable("v86 emülatörü bulunamadı; tools/setup_v86.sh çalıştırın.")
    with tempfile.TemporaryDirectory() as tmp:
        runner, img, keys_file = (os.path.join(tmp, n) for n in ("run.cjs", "disk.img", "keys.json"))
        with open(runner, "w", encoding="utf-8") as fh: fh.write(RUNNER)
        with open(img, "wb") as fh: fh.write(image)
        with open(keys_file, "w", encoding="utf-8") as fh: json.dump(list(keys or []), fh)
        disk_file = os.path.join(tmp, "disk.bin")
        if disk is not None:
            with open(disk_file, "wb") as fh: fh.write(disk)
        env = dict(os.environ)
        if net: env["CAN_NET"] = net
        if frame: env["CAN_FRAME"] = "1"
        if hd: env["CAN_BOOT_HD"] = "1"
        if mem: env["CAN_MEM"] = ",".join(f"{a:x}:{n:x}" for a, n in mem)
        proc = subprocess.run([node, runner, directory, img, str(seconds), until, keys_file] + ([disk_file] if disk is not None else []),
                              capture_output=True, text=True, timeout=seconds + 30, env=env)
        disk_after = None
        if disk is not None:
            with open(disk_file, "rb") as fh: disk_after = fh.read()
    lines = [l for l in proc.stdout.splitlines() if l.startswith("{")]
    if not lines:
        raise EmulatorUnavailable("Emülatör sonuç vermedi: " + (proc.stderr.strip() or proc.stdout.strip())[:300])
    result = json.loads(lines[-1])
    if disk_after is not None:
        result["disk"] = disk_after
    return result


def frame_pixels(result):
    """(width, height, rows of (r, g, b)) of the mode 13h frame in a `boot` result, or None."""
    import base64
    frame = result.get("frame")
    if not frame:
        return None
    raw, palette = base64.b64decode(frame["pixels"]), frame["palette"]
    rgb = [((palette[p] >> 16) & 255, (palette[p] >> 8) & 255, palette[p] & 255) for p in range(256)]
    return 320, 200, [[rgb[raw[y * 320 + x]] for x in range(320)] for y in range(200)]


def save_png(result, path, scale=2):
    """Writes the mode 13h frame of a `boot` result as a PNG (no external library)."""
    import struct
    import zlib
    w, h, rows = frame_pixels(result)
    data = b""
    for row in rows:
        line = b"".join(bytes(px) * scale for px in row)
        data += (b"\0" + line) * scale
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w * scale, h * scale, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh: fh.write(png)


def svga_png(result: dict, path: str) -> bool:
    """Writes the VBE frame of `boot(..., frame=True)` as an RGB PNG; False when there is none."""
    import base64, struct, zlib
    f = result.get("svgaFrame")
    if not f:
        return False
    w, h = f["w"], f["h"]
    px = base64.b64decode(f["pixels"])
    if f.get("bpp") == 32:      # little-endian 0x00RRGGBB words: bytes B, G, R, X
        raw = b"".join(b"\x00" + b"".join(bytes((px[i + 2], px[i + 1], px[i])) for i in range(y * w * 4, (y + 1) * w * 4, 4)) for y in range(h))
    else:
        pal = [((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in f["palette"]]
        raw = b"".join(b"\x00" + b"".join(bytes(pal[b]) for b in px[y * w:(y + 1) * w]) for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    return True


def read_mem(result: dict, address: int) -> bytes:
    """The bytes of `boot(..., mem=[(address, n)])`."""
    import base64
    return base64.b64decode(result["mem"][str(address)])


def read_u32(result: dict, address: int, base: int, index: int = 0) -> int:
    """The 32-bit word at `base + 4 * index` of the dump that starts at `address`... (little endian)."""
    data = read_mem(result, address)
    return int.from_bytes(data[(base - address) + 4 * index:(base - address) + 4 * index + 4], "little")
