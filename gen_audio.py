#!/usr/bin/env python3
"""生成 79 张知识卡的朗读音频：3 个 Edge TTS 音色（晓晓 / 晓伊 / 云希），用 lame 压到 32kbps 单声道 24kHz mp3。
用法：python3 gen_audio.py            # 只补缺失的
      python3 gen_audio.py --voice xiaoxiao
      python3 gen_audio.py --force    # 全部重生成
依赖：edge-tts（pip3 install --user -U edge-tts）、lame（brew install lame）
"""
import argparse, json, os, subprocess, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "_raw_audio")
VOICES = {
    "xiaoxiao": ("zh-CN-XiaoxiaoNeural", "晓晓 · 温柔女老师"),
    "xiaoyi": ("zh-CN-XiaoyiNeural", "晓伊 · 活泼少女"),
    "yunxi": ("zh-CN-YunxiNeural", "云希 · 阳光少年"),
}
CIRCLED = {"①": "第一，", "②": "第二，", "③": "第三，", "④": "第四，", "⑤": "第五，", "⑥": "第六，"}


def join_parts(parts):
    out = ""
    for p in parts:
        p = str(p).strip()
        if not p:
            continue
        if not out:
            out = p
        elif out[-1] in "？！。：；":
            out += p
        else:
            out += "。" + p
    return out


def table_speech(tb):
    head, rows = tb["head"], tb["rows"]
    segs = []
    if len(head) >= 3 and head[1] and head[2]:
        for r in rows:
            if len(r) >= 3:
                segs.append("%s：%s，%s；%s，%s" % (r[0], head[1], r[1], head[2], r[2]))
    else:
        for r in rows:
            segs.append("，".join(r))
    return "。".join(segs)


def speech_text(it):
    if it.get("speech"):
        t = it["speech"]
    else:
        parts = [it["q"]]
        if it.get("a"):
            parts += it["a"]
        if it.get("kv"):
            parts += ["%s，%s" % (r[0], r[1]) for r in it["kv"]]
        if it.get("table"):
            parts.append(table_speech(it["table"]))
        if it.get("tip"):
            parts.append("%s：%s" % (it.get("tipk") or "提示", it["tip"]))
        t = join_parts(parts)
    for k, v in CIRCLED.items():
        t = t.replace(k, v)
    t = (t.replace(" → ", "，").replace("→", "，")
          .replace(" ＞ ", "大于").replace("＞", "大于")
          .replace(" ＜ ", "小于").replace("＜", "小于")
          .replace("～", "到").replace("×", "乘").replace("÷", "除以")
          .replace("＝", "等于").replace(" + ", "和").replace("+", "和")
          .replace("____", "什么"))
    # 去掉多余空格与重复标点
    t = t.replace(" 。", "。").replace("，，", "，").replace("。。", "。")
    return t.strip()


def ensure_dir(p):
    os.makedirs(p, exist_ok=True)


def tts_once(voice, text, raw_path):
    cmd = [sys.executable, "-m", "edge_tts", "--voice", voice, "--text", text, "--write-media", raw_path]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=22)
    except subprocess.TimeoutExpired:
        return False
    return os.path.exists(raw_path) and os.path.getsize(raw_path) > 2000


def compress(raw_path, out_path):
    tmp = out_path + ".tmp"
    cmd = ["lame", "--cbr", "-b", "32", "--resample", "24", "-q", "5", "--silent", raw_path, tmp]
    subprocess.run(cmd, check=True, capture_output=True)
    os.replace(tmp, out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="all")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--retries", type=int, default=8)
    args = ap.parse_args()
    data = json.load(open(os.path.join(BASE, "data.json"), encoding="utf-8"))
    items = [it for l in data["lessons"] for it in l["items"]]
    voices = list(VOICES) if args.voice == "all" else [args.voice]
    ensure_dir(RAW)
    total = 0
    failed = []
    for v in voices:
        ev, label = VOICES[v]
        outdir = os.path.join(BASE, "audio", v)
        rawdir = os.path.join(RAW, v)
        ensure_dir(outdir); ensure_dir(rawdir)
        print("== voice %s (%s) ==" % (v, label), flush=True)
        for it in items:
            out = os.path.join(outdir, it["id"] + ".mp3")
            if os.path.exists(out) and os.path.getsize(out) > 2000 and not args.force:
                continue
            text = speech_text(it)
            raw = os.path.join(rawdir, it["id"] + ".mp3")
            ok = False
            for attempt in range(1, args.retries + 1):
                try:
                    if os.path.exists(raw):
                        os.remove(raw)
                except OSError:
                    pass
                if tts_once(ev, text, raw):
                    ok = True
                    break
                time.sleep(min(1.2 + attempt * 0.8, 5))
            if not ok:
                print("  FAIL %s %s (%d chars)" % (v, it["id"], len(text)), flush=True)
                failed.append((v, it["id"])); total += 1
                continue
            compress(raw, out)
            try:
                os.remove(raw)
            except OSError:
                pass
            print("  ok %s %s %.1fKB" % (v, it["id"], os.path.getsize(out) / 1024.0), flush=True)
            total += 1
            time.sleep(1.2)
    try:
        os.rmdir(RAW) if not os.listdir(RAW) else None
    except OSError:
        pass
    # 汇总
    for v in voices:
        d = os.path.join(BASE, "audio", v)
        fs = [f for f in os.listdir(d) if f.endswith(".mp3")] if os.path.isdir(d) else []
        size = sum(os.path.getsize(os.path.join(d, f)) for f in fs)
        print("%s: %d/%d files, %.2f MB" % (v, len(fs), len(items), size / 1048576.0))
    print("new files this run:", total)
    if failed:
        print("FAILED:", failed)
        sys.exit(1)


if __name__ == "__main__":
    main()
