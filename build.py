#!/usr/bin/env python3
"""把 data.json + quiz.json + 插图打包进单文件 index.html，并生成 manifest 与 sw.js。"""
import base64, hashlib, json, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))

def main():
    data = json.load(open(os.path.join(BASE, "data.json"), encoding="utf-8"))
    quiz = json.load(open(os.path.join(BASE, "quiz.json"), encoding="utf-8"))
    # 只打包用到的插图，转成 data URI
    used = []
    for l in data["lessons"]:
        for it in l["items"]:
            if it.get("img") and it["img"] not in used:
                used.append(it["img"])
    images = {}
    missing = []
    for k in used:
        p = os.path.join(BASE, "assets", k + ".png")
        if not os.path.exists(p):
            missing.append(k); continue
        images[k] = "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode("ascii")
    if missing:
        print("缺少插图:", missing); sys.exit(1)

    # 音频：晓晓内嵌（离线可用）；晓伊、云希外置按需加载（首次联网，SW 运行时缓存）
    audio = {}
    ext = {"xiaoyi": {}, "yunxi": {}}
    audio_missing = []
    for l in data["lessons"]:
        for it in l["items"]:
            cid = it["id"]
            p = os.path.join(BASE, "audio", "xiaoxiao", cid + ".mp3")
            if not os.path.exists(p):
                audio_missing.append("xiaoxiao/" + cid); continue
            audio[cid] = base64.b64encode(open(p, "rb").read()).decode("ascii")
            for v in ("xiaoyi", "yunxi"):
                pv = os.path.join(BASE, "audio", v, cid + ".mp3")
                if not os.path.exists(pv):
                    audio_missing.append(v + "/" + cid); continue
                ext[v][cid] = "./audio/%s/%s.mp3" % (v, cid)
    if audio_missing:
        print("缺少音频 (%d):" % len(audio_missing), audio_missing[:12]); sys.exit(1)

    tpl = open(os.path.join(BASE, "app_template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    html = html.replace("/*__QUIZ__*/", json.dumps(quiz, ensure_ascii=False, separators=(",", ":")))
    html = html.replace("/*__IMAGES__*/", json.dumps(images, separators=(",", ":")))
    html = html.replace("/*__AUDIO__*/", json.dumps(audio, separators=(",", ":")))
    html = html.replace("/*__EXT_AUDIO__*/", json.dumps(ext, separators=(",", ":")))
    out = os.path.join(BASE, "index.html")
    open(out, "w", encoding="utf-8").write(html)
    ver = hashlib.sha256(html.encode("utf-8")).hexdigest()[:10]

    manifest = {
        "name": "生物八上 · 5 节课",
        "short_name": "生物八上",
        "description": "生物八年级上册 5 节课：79 张知识卡 + 随堂小测 + 错题本，晓晓朗读离线可用，3 种音色可切换。",
        "start_url": "./index.html",
        "scope": "./",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#FAF6EC",
        "theme_color": "#FAF6EC",
        "lang": "zh-CN",
        "icons": [
            {"src": "./icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "./icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    open(os.path.join(BASE, "manifest.webmanifest"), "w", encoding="utf-8").write(
        json.dumps(manifest, ensure_ascii=False, indent=2))

    sw = """const CACHE = 'bio8a-%s';
const ASSETS = ['./', './index.html', './manifest.webmanifest', './icon-180.png', './icon-192.png', './icon-512.png'];
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(ASSETS); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    // 打开 App：在线时优先拿最新版，断网时用缓存
    e.respondWith(fetch(req).then(function (res) {
      if (res && res.ok) { var copy = res.clone(); caches.open(CACHE).then(function (c) { c.put('./index.html', copy); }); }
      return res;
    }).catch(function () { return caches.match('./index.html'); }));
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(function (hit) {
    if (hit) return hit;
    return fetch(req).then(function (res) {
      if (res && res.ok) { var copy = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, copy); }); }
      return res;
    });
  }));
});
""" % ver
    open(os.path.join(BASE, "sw.js"), "w", encoding="utf-8").write(sw)

    cards = sum(len(l["items"]) for l in data["lessons"])
    qs = sum(len(q["questions"]) for q in quiz["quizzes"])
    print("index.html %.2f MB | cards %d | quiz %d (%d sets) | images %d | embedded audio %d | ext audio %d | cache %s" % (
        len(html.encode("utf-8")) / 1048576.0, cards, qs, len(quiz["quizzes"]), len(images), len(audio), sum(len(x) for x in ext.values()), ver))

if __name__ == "__main__":
    main()
