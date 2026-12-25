#!/usr/bin/env python3
"""生成一页图版《使用指南_香姐.png》（微信可直接转发；1080px 宽）。"""
import base64, io, pathlib
import qrcode
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent
QR_URL = "https://hy1977-27.github.io/learn-bio/"
_q = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=2)
_q.add_data(QR_URL); _q.make(fit=True)
_qimg = _q.make_image(fill_color="#20302A", back_color="white").convert("RGB").resize((360, 360))
_buf = io.BytesIO(); _qimg.save(_buf, format="PNG")
qr_b64 = base64.b64encode(_buf.getvalue()).decode("ascii")

HTML = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
:root{--bg:#FAF6EC;--ink:#20302A;--ink2:#5F6F66;--ink3:#8E9A92;--card:#fff;--line:#EBE1D1;--soft:#FBF8F1;
--green:#2F7A57;--green-d:#1B5541;--green-l:#E6F1EA;--amber:#C0731F;--amber-l:#FBF0DF;--amber-s:#ECD6B3;
--red:#C9583F;--red-l:#FBECE7;--l3:#3E9A6E;--l4:#2C7F95;--l5:#1E6B5A;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;-webkit-font-smoothing:antialiased}
.page{width:540px;padding:26px 24px 24px;background:var(--bg)}
.hero{position:relative;overflow:hidden;border-radius:22px;padding:20px 20px 18px;color:#F7F1E4;background:linear-gradient(150deg,#338560 0%,#1E5B43 100%);box-shadow:0 10px 24px rgba(27,85,65,.22)}
.hero::after{content:"";position:absolute;right:-50px;top:-70px;width:180px;height:180px;border-radius:50%;background:rgba(255,255,255,.08)}
.hero::before{content:"";position:absolute;left:-40px;bottom:-80px;width:150px;height:150px;border-radius:50%;background:rgba(255,255,255,.05)}
.hero>*{position:relative;z-index:1}
.hero h1{margin:0;font-size:30px;font-weight:800;letter-spacing:.5px;line-height:1.25}
.hero p{margin:6px 0 0;font-size:15px;opacity:.9;letter-spacing:.3px}
.dots{display:flex;gap:5px;margin-top:12px}
.dots i{display:block;width:26px;height:5px;border-radius:99px;background:rgba(255,255,255,.26)}
.dots i:nth-child(1){background:#E59A6E}.dots i:nth-child(2){background:#EFC067}.dots i:nth-child(3){background:#7FC79C}.dots i:nth-child(4){background:#7BBFD2}.dots i:nth-child(5){background:#F5D9A8}

.qr{display:flex;gap:14px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:20px;padding:12px 14px 12px 12px;margin-top:14px;box-shadow:0 4px 14px rgba(38,55,45,.05)}
.qr img{width:128px;height:128px;object-fit:contain;flex:none;border-radius:10px;border:1px solid var(--line);padding:3px;background:#fff}
.qr h2{margin:0 0 4px;font-size:20px;font-weight:800;color:var(--green-d)}
.qr .link{font-size:13.5px;font-weight:700;color:var(--green-d);word-break:break-all;margin:0 0 6px}
.qr p{margin:0;font-size:13.5px;line-height:1.55;color:var(--ink2)}
.qr p.hot{margin-top:7px;color:#7A551F;background:var(--amber-l);border-radius:9px;padding:6px 8px;font-weight:700;font-size:13px;line-height:1.5}

.card{position:relative;background:#fff;border:1px solid var(--line);border-radius:18px;padding:13px 15px 12px 15px;margin-top:11px;box-shadow:0 3px 10px rgba(38,55,45,.04)}
.card h2{margin:0 0 7px;font-size:17.5px;font-weight:800;line-height:1.35;display:flex;align-items:center;gap:8px}
.num{flex:none;width:25px;height:25px;border-radius:8px;background:var(--lcl,var(--green-l));color:var(--lcd,var(--green-d));font-size:14px;font-weight:800;display:flex;align-items:center;justify-content:center}
.card p{margin:0 0 5px;font-size:14.5px;line-height:1.62;color:var(--ink)}
.card p:last-child{margin-bottom:0}
.card ul{margin:0;padding:0;list-style:none}
.card li{position:relative;padding-left:14px;margin:0 0 5px;font-size:14.5px;line-height:1.62;color:var(--ink)}
.card li:last-child{margin-bottom:0}
.card li::before{content:"";position:absolute;left:1px;top:.72em;width:5px;height:5px;border-radius:50%;background:var(--lc,var(--green))}
.card b{font-weight:800}
.small{font-size:12.5px!important;color:var(--ink2)!important;line-height:1.58!important}
.voices{display:flex;flex-direction:column;gap:5px;margin:5px 0 7px}
.v{font-size:13.5px;line-height:1.5;background:var(--soft);border:1px solid var(--line);border-radius:9px;padding:5px 9px;color:var(--ink2)}
.v b{color:var(--ink);margin-right:2px}
.v.def{background:var(--green-l);border-color:#CFE3D6}
.teacher{background:linear-gradient(150deg,#FFF7E8 0%,#FBE8CA 100%);border-color:#F1DDBD}
.teacher h2{color:#4B3315}
.teacher li::before{background:var(--amber)}
.foot{margin-top:13px;text-align:center;font-size:12px;color:var(--ink3);line-height:1.7}
.c1{--lc:#C9583F;--lcd:#9E3F2B;--lcl:#FBECE7}
.c2{--lc:#D98B2B;--lcd:#A86518;--lcl:#FBF0DF}
.c3{--lc:#3E9A6E;--lcd:#2A7552;--lcl:#E6F3EC}
.c4{--lc:#2C7F95;--lcd:#1F6073;--lcl:#E4F1F5}
</style></head><body><div class="page">
  <div class="hero">
    <h1>生物八上 · 5 节课</h1>
    <p>使用指南 · 扫码就能用，不用注册、不收费</p>
    <div class="dots"><i></i><i></i><i></i><i></i><i></i></div>
  </div>

  <div class="qr">
    <img src="data:image/png;base64,__QR__" alt="二维码">
    <div>
      <h2>微信 / 相机扫码打开</h2>
      <p class="link">hy1977-27.github.io/learn-bio/</p>
      <p>5 节课 · 79 张知识卡 · 59 道小测题</p>
      <p class="hot">扫码秒开。打开后首页会自动在后台下载「离线包」（晓晓朗读 + 插图，约 9MB）；等进度条走完显示「离线包已就绪」，断网也能学、能测、能听朗读。</p>
    </div>
  </div>

  <div class="card c1">
    <h2><span class="num">1</span>装到手机主屏幕（像 App 一样）</h2>
    <p><b>iPhone：</b>用 Safari 打开 → 点「分享」→「添加到主屏幕」</p>
    <p><b>安卓：</b>用 Chrome 打开 → 右上角菜单 →「安装应用」或「添加到主屏幕」</p>
  </div>

  <div class="card c3">
    <h2><span class="num">2</span>每天怎么学</h2>
    <ul>
      <li>首页点「<b>开始今天的学习</b>」，每次新学 10 张，约 8–10 分钟。</li>
      <li>先看知识卡，巩固时<b>先在心里答</b>，再点「看一下答案」，然后选 忘了 / 有点模糊 / 记住了。</li>
      <li>如实选择就好，系统会自动安排几天后再复习。</li>
    </ul>
  </div>

  <div class="card c2">
    <h2><span class="num">3</span>随堂小测 + 错题本</h2>
    <ul>
      <li>学完一课的卡片，就解锁这一课小测（8–10 题，选择 / 判断 / 填空），做完立刻出分数和解析。</li>
      <li><b>答错自动进错题本</b>，对应知识点当天重新排进复习；错题重做答对一次就移出。</li>
      <li>5 课全部学完，解锁「综合测验」15 题。</li>
    </ul>
  </div>

  <div class="card c4">
    <h2><span class="num">4</span>换朗读声音</h2>
    <p>「设置」→「朗读音色」，点一行就切换并试听：</p>
    <div class="voices">
      <span class="v def"><b>晓晓</b>温柔女老师 · 默认，离线包下完后离线可用</span>
      <span class="v"><b>晓伊</b>活泼少女 · 第一次需联网，之后离线也能听</span>
      <span class="v"><b>云希</b>阳光少年 · 第一次需联网，之后离线也能听</span>
    </div>
    <p class="small">没网时自动用晓晓读。iPhone 记得打开机身侧面的静音键，不然听不到声音。</p>
  </div>

  <div class="card teacher">
    <h2>📌 给香姐的话</h2>
    <ul>
      <li>进度、分数、错题只保存在<b>学生自己的手机</b>上，老师看不到全班汇总，也不需要账号。</li>
      <li>换手机或清浏览器数据会清零；想重新开始：「设置」→「清空学习记录」。</li>
      <li>学生平时没网？提前在家或连 WiFi 扫码打开一次，等首页显示「<b>离线包已就绪 95/95</b>」即可；中途关掉也没关系，下次联网会接着下。</li>
    </ul>
  </div>

  <div class="foot">生物八上 · 5 节课 v1.2 · 79 张知识卡 + 59 道小测题 + 16 张原文插图</div>
</div></body></html>"""

HTML = HTML.replace("__QR__", qr_b64)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 540, "height": 900}, device_scale_factor=2)
    pg.set_content(HTML)
    pg.wait_for_timeout(400)
    h = pg.evaluate("document.documentElement.scrollHeight")
    pg.set_viewport_size({"width": 540, "height": h})
    pg.wait_for_timeout(150)
    out = str(BASE / "使用指南_香姐.png")
    pg.screenshot(path=out, full_page=True)
    print("saved", out, "height(css)=", h)
    b.close()
