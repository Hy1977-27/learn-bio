#!/usr/bin/env python3
"""把 data.json + quiz.json + 插图打包进单文件 index.html，并生成 manifest 与 sw.js。"""
import base64, hashlib, json, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))

def main():
    data = json.load(open(os.path.join(BASE, "data.json"), encoding="utf-8"))
    quiz = json.load(open(os.path.join(BASE, "quiz.json"), encoding="utf-8"))
    # 插图外置（按卡懒加载，进入离线包）；不再 base64 内嵌，首页保持百 KB 级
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
        images[k] = "./assets/" + k + ".png"
    if missing:
        print("缺少插图:", missing); sys.exit(1)

    # 音频全部外置：晓晓进离线包（首次打开后台下载），晓伊/云希按需加载后运行时缓存
    ext = {"xiaoxiao": {}, "xiaoyi": {}, "yunxi": {}}
    audio_missing = []
    for l in data["lessons"]:
        for it in l["items"]:
            cid = it["id"]
            for v in ("xiaoxiao", "xiaoyi", "yunxi"):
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
    html = html.replace("/*__EXT_AUDIO__*/", json.dumps(ext, separators=(",", ":")))
    out = os.path.join(BASE, "index.html")
    open(out, "w", encoding="utf-8").write(html)
    ver = hashlib.sha256(html.encode("utf-8")).hexdigest()[:10]

    manifest = {
        "name": "生物八上 · 5 节课",
        "short_name": "生物八上",
        "description": "生物八年级上册 5 节课：79 张知识卡 + 随堂小测 + 错题本，3 种朗读音色，离线包后台下载。",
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

    sw = """const CACHE = 'bio8a-app-%s';
const AUDIO_CACHE = 'bio8a-audio-v1';
const ASSETS = ['./', './index.html', './manifest.webmanifest', './icon-180.png', './icon-192.png', './icon-512.png'];
function fetchWithTimeout(req, ms) {
  return new Promise(function (resolve, reject) {
    var done = false;
    var timer = setTimeout(function () { if (!done) { done = true; reject(new Error('timeout')); } }, ms);
    fetch(req).then(function (res) {
      if (done) return;
      done = true; clearTimeout(timer); resolve(res);
    }, function (err) {
      if (done) return;
      done = true; clearTimeout(timer); reject(err);
    });
  });
}
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(ASSETS); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    // 只清旧版 App 壳缓存；保留离线包缓存 bio8a-audio-v1 与其他站点的缓存
    return Promise.all(ks.filter(function (k) { return k.indexOf('bio8a-app-') === 0 && k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    // 打开 App：在线优先拿最新版（6 秒拿不到就先用缓存，避免慢网白屏），断网直接用缓存
    e.respondWith(fetchWithTimeout(req, 6000).then(function (res) {
      if (res && res.ok) { var copy = res.clone(); caches.open(CACHE).then(function (c) { c.put('./index.html', copy); }); }
      return res;
    }).catch(function () { return caches.match('./index.html'); }));
    return;
  }
  if (url.pathname.indexOf('/audio/') >= 0 || url.pathname.indexOf('/assets/') >= 0) {
    // 音频 / 插图：先查缓存（离线包或之前播放/看过的），没有就联网取并存入音频缓存
    e.respondWith(caches.match(req, { ignoreSearch: true }).then(function (hit) {
      if (hit) return hit;
      return fetch(req).then(function (res) {
        if (res && res.ok) { var copy = res.clone(); caches.open(AUDIO_CACHE).then(function (c) { c.put(req, copy); }); }
        return res;
      });
    }));
    return;
  }
  // 其他静态资源：缓存优先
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
    print("index.html %.1f KB | cards %d | quiz %d (%d sets) | ext images %d | ext audio %d | offline pack %d | cache %s" % (
        len(html.encode("utf-8")) / 1024.0, cards, qs, len(quiz["quizzes"]), len(images), sum(len(x) for x in ext.values()), len(images) + len(ext["xiaoxiao"]), ver))

if __name__ == "__main__":
    main()
