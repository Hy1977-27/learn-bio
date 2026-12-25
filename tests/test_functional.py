#!/usr/bin/env python3
"""功能自测：Chromium 手机仿真跑完整流程；WebKit 320×568 检查窄屏布局。"""
import pathlib, subprocess, sys, time
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
SHOTS = BASE / "_screens"
SHOTS.mkdir(exist_ok=True)
PORT = 8841
URL = "http://127.0.0.1:%d/index.html" % PORT

srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                       cwd=str(BASE), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)

def check(cond, msg):
    print(("  ok  " if cond else "  FAIL") + "  " + msg)
    if not cond:
        check.fails += 1
check.fails = 0

def no_overflow(page, label):
    w = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    check(w[0] <= w[1], "no horizontal overflow: %s (%s <= %s)" % (label, w[0], w[1]))

def view_name(page):
    return page.evaluate("__bio.view ? __bio.view.name : ''")

def finish_session(page, grades=None, shot_long=None):
    """按当前 session 一直走到 done。grades: 每次 recall 的评分函数 f(index) -> 0/1/2"""
    guard = 0
    recall_i = 0
    saw_revealed = False
    while view_name(page) == 'session' and guard < 300:
        guard += 1
        st = page.evaluate("({mode:__bio.session.cards[__bio.session.i].mode, rev:__bio.session.revealed, requeued:!!__bio.session.cards[__bio.session.i].requeued})")
        if st['mode'] == 'learn':
            page.click('[data-act="next-learn"]')
        else:
            if not st['rev']:
                page.click('[data-act="reveal"]')
                if shot_long and not saw_revealed:
                    page.wait_for_timeout(150)
                    page.screenshot(path=str(SHOTS / shot_long), full_page=True)
                    saw_revealed = True
                continue
            g = grades(recall_i) if grades else 2
            page.click('.grade[data-g="%d"]' % g)
            recall_i += 1
        page.wait_for_timeout(30)
    check(view_name(page) == 'done', "session reaches done (guard=%d, recalls=%d)" % (guard, recall_i))

def quiz_cur(page):
    return page.evaluate("(()=>{const z=__bio.quiz; const q=__bio.QQ[z.qids[z.i]]; return {id:q.id,type:q.type,answer:q.answer,answers:q.answers,options:q.options};})()")

def answer_current(page, correct=True):
    info = quiz_cur(page)
    if info['type'] == 'single':
        idx = info['answer'] if correct else (info['answer'] + 1) % len(info['options'])
        page.click('.opt[data-v="%d"]' % idx)
    elif info['type'] == 'judge':
        v = info['answer'] if correct else (not info['answer'])
        page.click('.opt.judge[data-v="%s"]' % ('1' if v else '0'))
    else:
        page.fill('#fillInput', info['answers'][0] if correct else '乱写的答案')
        page.click('[data-act="submit-fill"]')
    page.wait_for_timeout(80)
    return info

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(**p.devices["iPhone 13"])
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append("console:" + m.text) if m.type == "error" else None)
        page.goto(URL)
        page.wait_for_timeout(500)

        print("\n== 1. 首页 ==")
        check("生物八上" in page.title(), "title loaded")
        check("5 节课" in page.locator(".brand-sub").inner_text(), "brand sub shows 5 节课")
        check(page.locator('[data-act="open-lesson"]').count() == 5, "home lists 5 lessons")
        check(page.locator('[data-act="start-daily"]').count() == 1, "home shows start-daily")
        check(page.locator('[data-act="open-quizhub"]').count() == 1, "home shows quiz banner")
        page.wait_for_function("window.__bio && __bio.pack && __bio.pack.done === true", timeout=20000)
        pk = page.evaluate("({total:__bio.pack.total, cached:__bio.pack.cached, done:__bio.pack.done})")
        check(pk["total"] == 95 and pk["cached"] == 95, "offline pack auto-downloads 95 files (79 audio + 16 images): %s" % pk)
        check(page.locator('.pack-card[data-state="done"]').count() == 1, "home pack banner shows done state")
        page.screenshot(path=str(SHOTS / "01b_home_pack_done.png"), full_page=True)
        no_overflow(page, "home")
        page.screenshot(path=str(SHOTS / "01_home.png"), full_page=True)

        print("\n== 2. 今日学习：10 张新学 + 巩固 ==")
        page.click('[data-act="start-daily"]')
        page.wait_for_timeout(200)
        check(page.locator(".s-phase").inner_text().startswith("新学 1 / 10"), "phase label 新学 1 / 10")
        # 默认音色 晓晓：外置 mp3 可解码播放
        page.click('.s-top [data-act="speak"]')
        page.wait_for_timeout(800)
        a = page.evaluate("(()=>{const a=__bio.audio;return a?{paused:a.paused,ct:a.currentTime,dur:a.duration,key:__bio.audioKey,src:a.currentSrc.slice(0,5),err:a.error?a.error.code:null}:null})()")
        check(bool(a) and (a["dur"] or 0) > 1.0, "xiaoxiao mp3 decoded (duration > 1s): %s" % a)
        check(bool(a) and a["key"] == "xiaoxiao/l1-01", "default voice is xiaoxiao for l1-01")
        check("audio/xiaoxiao/l1-01.mp3" in page.evaluate("__bio.audio.currentSrc"), "xiaoxiao src is external ./audio/xiaoxiao/")
        check(a and a["paused"] is False and a["ct"] > 0, "audio is playing before switching card")
        no_overflow(page, "learn card")
        page.screenshot(path=str(SHOTS / "02_learn.png"), full_page=True)
        # 第一张学习卡模板里没有图片；用第 11 张（l1-11 有图）另测
        for k in range(10):
            if k == 0:
                check(page.locator(".q-title").inner_text().startswith("什么是病原体"), "first card is l1-01")
                # 点「学会了，下一张」→ 正在播放的朗读应立即停止（paused + 进度归零 + audioKey 清空）
                page.click('[data-act="next-learn"]')
                page.wait_for_timeout(150)
                a2 = page.evaluate("(()=>{const a=__bio.audio;return {paused:a.paused,ct:a.currentTime,key:__bio.audioKey,q:document.querySelector('.q-title').innerText}})()")
                check(a2["paused"] is True and a2["ct"] == 0 and a2["key"] is None, "next-learn stops audio immediately: %s" % a2)
                check(a2["q"].startswith("什么是传染病"), "next-learn moved to l1-02")
                continue
            if k == 8:
                page.screenshot(path=str(SHOTS / "02b_learn_card9.png"), full_page=True)
            page.click('[data-act="next-learn"]')
            page.wait_for_timeout(20)
        check(page.locator(".s-phase").inner_text().startswith("巩固 1 / 10"), "phase label 巩固 1 / 10")
        # 巩固：第一张忘了（追加再练），第二张模糊，其余记住
        page.click('[data-act="reveal"]')
        page.wait_for_timeout(100)
        check(page.locator(".grade-row").count() == 1, "reveal shows grade row")
        no_overflow(page, "recall revealed")
        page.screenshot(path=str(SHOTS / "03_recall_revealed.png"), full_page=True)
        finish_session(page, grades=lambda i: (0 if i == 0 else (1 if i == 1 else 2)))
        st = page.evaluate("(()=>{const s=__bio.state; return {prog:s.prog, n:s.stats.days[new Date().toISOString().slice(0,10)]||null, days:s.stats.days, last:s.stats.last, streak:s.stats.streak, view:__bio.view.name}})()")
        today = page.evaluate("(()=>{const d=new Date(); const p=n=>String(n).length<2?'0'+n:''+n; return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate());})()")
        page.screenshot(path=str(SHOTS / "04_done.png"), full_page=True)
        check(st['prog'].get('l1-01', {}).get('wrong') == 1, "l1-01 graded forgot -> wrong=1")
        check(st['prog'].get('l1-01', {}).get('due') == page.evaluate("(()=>{const d=new Date(); d.setDate(d.getDate()+1); const p=n=>String(n).length<2?'0'+n:''+n; return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate());})()"), "l1-01 due tomorrow")
        check(st['prog'].get('l1-02', {}).get('step') == 0, "l1-02 fuzzy -> step 0")
        check(st['prog'].get('l1-03', {}).get('step') == 1, "l1-03 remembered -> step 1 (+3 days)")
        check(len(st['prog']) == 10, "10 cards learned")
        check(st['streak'] == 1 and st['last'] == today, "streak = 1 today")
        check("今天的任务" in page.locator(".hero-title").inner_text(), "done -> home not yet; check done page title") if False else None
        check("完成啦" in page.locator(".done-title").inner_text(), "done page title")
        page.click('[data-act="go-home"]')
        page.wait_for_timeout(100)
        check("今天的任务" in page.locator(".hero-title").inner_text(), "home hero shows 今天的任务完成啦")
        check("10 / 79" in page.locator(".hp-text").inner_text(), "hero progress 10 / 79")
        no_overflow(page, "home after daily")

        print("\n== 3. 第 1 课详情 + 学完解锁小测 ==")
        page.click('[data-act="open-lesson"][data-id="l1"]')
        page.wait_for_timeout(100)
        check("传染病与免疫" in page.locator(".scene-title").inner_text(), "lesson title")
        check(page.locator(".quiz-entry.locked").count() == 1, "quiz locked before finishing lesson")
        check(page.locator(".sec-label").count() == 4, "lesson 1 has 4 sections")
        no_overflow(page, "lesson detail")
        page.screenshot(path=str(SHOTS / "05_lesson.png"), full_page=True)
        # 打开单张卡 → 读一遍 → 返回课程页：音频应立即停止
        page.click('[data-act="open-item"][data-id="l1-12"]')
        page.wait_for_timeout(150)
        page.click('.item-card [data-act="speak"]')
        page.wait_for_timeout(600)
        ai = page.evaluate("(()=>{const a=__bio.audio;return {paused:a.paused,ct:a.currentTime,key:__bio.audioKey}})()")
        check(ai["key"] == "xiaoxiao/l1-12" and ai["paused"] is False, "item detail speak plays l1-12")
        page.click('.sub-top [data-act="back"]')
        page.wait_for_timeout(150)
        ab = page.evaluate("(()=>{const a=__bio.audio;return {paused:a.paused,ct:a.currentTime,key:__bio.audioKey}})()")
        check(ab["paused"] is True and ab["ct"] == 0 and ab["key"] is None, "back from item detail stops audio: %s" % ab)
        check(view_name(page) == 'lesson', "back from item returns to lesson")
        page.click('[data-act="start-lesson"]')
        page.wait_for_timeout(150)
        check(page.locator(".s-phase").inner_text().startswith("新学 1 / 9"), "lesson session: 9 new cards left")
        # 学习中读一遍 → 点退出：音频应立即停止
        page.click('.s-top [data-act="speak"]')
        page.wait_for_timeout(600)
        ae = page.evaluate("(()=>{const a=__bio.audio;return {paused:a.paused,ct:a.currentTime,key:__bio.audioKey}})()")
        check(ae["key"] == "xiaoxiao/l1-11" and ae["paused"] is False, "learn session speak plays l1-11")
        page.click('.s-exit[data-act="back"]')
        page.wait_for_timeout(150)
        ax = page.evaluate("(()=>{const a=__bio.audio;return {paused:a.paused,ct:a.currentTime,key:__bio.audioKey}})()")
        check(ax["paused"] is True and ax["ct"] == 0 and ax["key"] is None, "exit session stops audio: %s" % ax)
        check(view_name(page) == 'lesson', "exit returns to lesson page")
        page.click('[data-act="start-lesson"]')
        page.wait_for_timeout(150)
        check(page.locator(".s-phase").inner_text().startswith("新学 1 / 9"), "restart lesson session: 9 new cards left")
        finish_session(page, grades=lambda i: 2, shot_long="05b_lesson_recall.png")
        check("这一课学完啦" in page.locator(".done-title").inner_text(), "lesson done title")
        check(page.locator('[data-act="start-quiz-done"]').count() == 1, "done page shows quiz button when lesson unlocked")
        page.screenshot(path=str(SHOTS / "06_lesson_done.png"), full_page=True)

        print("\n== 4. 第 1 课随堂小测：答错→错题本→重做清空 ==")
        page.click('[data-act="start-quiz-done"]')
        page.wait_for_timeout(150)
        check(view_name(page) == 'quiz', "in quiz view")
        check(page.locator(".s-phase").inner_text().startswith("第1课小测 1 / 8"), "quiz header 1 / 8")
        no_overflow(page, "quiz single")
        page.screenshot(path=str(SHOTS / "07_quiz.png"), full_page=True)

        wrong_plan = {0, 2}
        for i in range(8):
            qinfo = answer_current(page, correct=(i not in wrong_plan))
            if i == 0:
                check(page.locator(".fb.bad").count() == 1, "wrong answer shows bad feedback")
                check("正确答案" in page.locator(".fb").inner_text(), "feedback includes correct answer")
                sw = page.evaluate("({wrong:Object.keys(__bio.state.wrong), due:__bio.state.prog['l1-03'].due})")
                check(sw['wrong'] == ['q1-01'], "q1-01 in wrong book after wrong answer")
                check(sw['due'] == today, "linked card l1-03 due today after wrong answer")
                no_overflow(page, "quiz feedback bad")
                page.screenshot(path=str(SHOTS / "08_quiz_feedback_bad.png"), full_page=True)
            if i == 1:
                check(page.locator(".fb.ok").count() == 1, "correct answer shows ok feedback")
                page.screenshot(path=str(SHOTS / "08b_quiz_feedback_ok.png"), full_page=True)
            if i == 6:
                check(page.locator(".fill-result").count() == 1, "fill feedback shows your answer + reference")
                page.screenshot(path=str(SHOTS / "08c_quiz_fill_fb.png"), full_page=True)
            check(qinfo['id'] == ['q1-01', 'q1-02', 'q1-03', 'q1-04', 'q1-05', 'q1-06', 'q1-07', 'q1-08'][i], "quiz order %s" % qinfo['id'])
            page.click('[data-act="next-quiz"]')
            page.wait_for_timeout(60)
        check(view_name(page) == 'quizdone', "quiz finished -> quizdone")
        txt = page.locator(".score-card").inner_text()
        check("6 / 8" in txt and "75%" in txt, "score shows 6 / 8, 75%% (got %s)" % txt.replace("\n", " "))
        qr = page.evaluate("__bio.state.quiz.l1")
        check(qr and qr['best'] == 75 and qr['attempts'] == 1, "state.quiz.l1 saved best 75, attempts 1")
        check(page.locator(".wrong-item").count() == 2, "quiz done lists 2 wrong questions")
        no_overflow(page, "quiz done")
        page.screenshot(path=str(SHOTS / "09_quiz_done.png"), full_page=True)

        page.click('[data-act="redo-wrong"]')
        page.wait_for_timeout(150)
        check(page.locator(".s-phase").inner_text().startswith("错题重做 1 / 2"), "wrong redo starts 1 / 2")
        for i in range(2):
            answer_current(page, correct=True)
            page.click('[data-act="next-quiz"]')
            page.wait_for_timeout(60)
        check(view_name(page) == 'quizdone', "wrong redo finished")
        check(page.locator(".wrong-item").count() == 0, "all wrong cleared after redo")
        check(page.evaluate("Object.keys(__bio.state.wrong).length") == 0, "wrong book empty in state")
        page.screenshot(path=str(SHOTS / "10_wrong_cleared.png"), full_page=True)
        page.click('[data-act="go-home"]')
        page.wait_for_timeout(80)

        print("\n== 5. 全学完 → 综合测验 ==")
        page.evaluate("""(()=>{const s=__bio.state; for (const id in __bio.ITEM){ if(!s.prog[id]) s.prog[id]={step:0,due:'2099-01-01',learned:'2026-01-01',last:'2026-01-01',reps:1,wrong:0}; } localStorage.setItem('bio8a-v1', JSON.stringify(s)); })()""")
        page.reload()
        page.wait_for_timeout(400)
        check("79 / 79" in page.locator(".hp-text").inner_text(), "after seeding all: 79 / 79")
        check("综合测验已解锁" in page.locator(".qb-count").inner_text(), "quiz banner says final unlocked")
        page.click('[data-act="open-quizhub"]')
        page.wait_for_timeout(120)
        check(page.locator('[data-act="start-quiz"]').count() == 6, "quiz hub: 5 lessons + final")
        check("最高 75 分" in page.locator('.list-card').first.inner_text(), "quiz hub shows l1 best 75")
        no_overflow(page, "quiz hub")
        page.screenshot(path=str(SHOTS / "11_quizhub.png"), full_page=True)
        page.click('[data-act="start-quiz"][data-id="final"]')
        page.wait_for_timeout(150)
        check(page.locator(".s-phase").inner_text().startswith("综合测验 1 / 15"), "final quiz 1 / 15")
        for i in range(15):
            answer_current(page, correct=(i != 0))
            if i == 0:
                check(page.locator(".fb.bad").count() == 1, "final q1 wrong feedback")
            page.click('[data-act="next-quiz"]')
            page.wait_for_timeout(25)
        check(view_name(page) == 'quizdone', "final quiz done")
        check("14 / 15" in page.locator(".score-card").inner_text(), "final score 14 / 15")
        fin = page.evaluate("__bio.state.quiz.final")
        check(fin and fin['best'] == 93, "state.quiz.final best 93")
        no_overflow(page, "final quiz done")
        page.screenshot(path=str(SHOTS / "11b_final_done.png"), full_page=True)

        page.click('[data-act="open-quizhub"]')
        page.wait_for_timeout(80)
        page.click('[data-act="open-wrong"]')
        page.wait_for_timeout(100)
        check(page.locator(".wrong-item").count() == 1, "wrong book lists 1 question")
        check("由病毒引起" in page.locator(".wrong-item").inner_text(), "wrong book shows f-01")
        no_overflow(page, "wrong book")
        page.screenshot(path=str(SHOTS / "12_wrongbook.png"), full_page=True)
        page.click('[data-act="redo-wrong"]')
        page.wait_for_timeout(120)
        answer_current(page, correct=True)
        page.click('[data-act="next-quiz"]')
        page.wait_for_timeout(80)
        check(page.locator(".wrong-item").count() == 0, "wrong book cleared after redo")
        check("错题全部清空" in page.locator(".score-badge").inner_text(), "wrong redo shows 错题全部清空")
        page.click('[data-act="open-wrong"]')
        page.wait_for_timeout(80)
        check("没有错题" in page.locator(".empty-box h2").inner_text(), "wrong book empty view")
        page.screenshot(path=str(SHOTS / "12b_wrong_empty.png"), full_page=True)
        page.click('[data-act="back"]')
        page.wait_for_timeout(80)
        page.click('[data-act="back"]')
        page.wait_for_timeout(80)
        check(view_name(page) == 'home', "back to home from wrong book")

        print("\n== 6. 设置 / 每日数量 / 重置 ==")
        page.click('[data-act="settings"]')
        page.wait_for_timeout(100)
        no_overflow(page, "settings")
        page.screenshot(path=str(SHOTS / "13_settings.png"), full_page=True)
        check(page.locator(".voice-row").count() == 3, "settings shows 3 voice rows")
        check("晓晓" in page.locator(".voice-row.on").inner_text(), "default selected voice is 晓晓")
        page.screenshot(path=str(SHOTS / "13b_voice_picker.png"), full_page=True)
        page.evaluate("navigator.serviceWorker.ready.then(()=>true)")
        page.click('.voice-row[data-v="xiaoyi"]')
        page.wait_for_timeout(1000)
        ai = page.evaluate("(()=>{const a=__bio.audio;return {key:__bio.audioKey,paused:a.paused,dur:a.duration,src:a.currentSrc,voice:__bio.state.settings.voice}})()")
        check(ai["voice"] == "xiaoyi" and ai["key"] == "xiaoyi/l1-01", "select xiaoyi -> state + audio key")
        check(ai["src"].endswith("/audio/xiaoyi/l1-01.mp3") and (ai["dur"] or 0) > 1.0, "xiaoyi external mp3 decoded: %s" % ai)
        page.click('[data-act="preview-voice"][data-v="yunxi"]')
        page.wait_for_timeout(800)
        check(page.evaluate("__bio.audioKey") == "yunxi/l1-01", "preview yunxi plays yunxi/l1-01")
        check("audio/yunxi/l1-01.mp3" in page.evaluate("__bio.audio.currentSrc"), "yunxi preview uses external src")
        cached = page.evaluate("""(async()=>{const ks=await caches.keys(); for(const k of ks){const c=await caches.open(k); const m=await c.match('./audio/xiaoyi/l1-01.mp3'); if(m) return true;} return false;})()""")
        check(bool(cached), "xiaoyi l1-01 cached by service worker after play")
        page.click('.voice-row[data-v="xiaoxiao"]')
        page.wait_for_timeout(600)
        check(page.evaluate("__bio.audioKey") == "xiaoxiao/l1-01", "switch back to xiaoxiao plays")
        check("audio/xiaoxiao/l1-01.mp3" in page.evaluate("__bio.audio.currentSrc"), "xiaoxiao plays from external (offline pack cached)")
        no_overflow(page, "settings voice section")
        page.click('[data-act="set-daily"][data-n="5"]')
        page.wait_for_timeout(60)
        check(page.evaluate("__bio.state.settings.dailyNew") == 5, "dailyNew changed to 5")
        check(page.locator(".seg-btn.on").inner_text() == "5 张", "seg on shows 5 张")
        page.click('[data-act="ask-reset"]')
        page.wait_for_timeout(60)
        check(page.locator(".confirm-box").count() == 1, "reset asks confirm")
        page.click('[data-act="do-reset"]')
        page.wait_for_timeout(100)
        check(page.evaluate("Object.keys(__bio.state.prog).length") == 0, "state cleared after reset")
        check(view_name(page) == 'home', "reset returns home")
        check("0 / 79" in page.locator(".hp-text").inner_text(), "home progress 0 / 79 after reset")

        print("\n== 7. Service Worker 离线 ==")
        page.evaluate("navigator.serviceWorker.ready.then(()=>true)")
        page.reload()
        page.wait_for_timeout(700)
        ctrl = page.evaluate("!!navigator.serviceWorker.controller")
        check(ctrl, "service worker controls page")
        ctx.set_offline(True)
        page.reload()
        page.wait_for_timeout(500)
        check(page.locator('[data-act="open-lesson"]').count() == 5, "offline reload renders home (5 lessons)")
        check("生物八上" in page.title(), "offline title ok")
        img_ok = page.evaluate("fetch('./assets/img1.png').then(r=>r.ok && (r.headers.get('content-type')||'').indexOf('image/png')>=0).catch(()=>false)")
        check(bool(img_ok), "offline: image img1.png served from offline pack cache")
        page.click('[data-act="start-daily"]')
        page.wait_for_timeout(200)
        page.click('.s-top [data-act="speak"]')
        page.wait_for_timeout(800)
        oa = page.evaluate("(()=>{const a=__bio.audio;return a?{paused:a.paused,ct:a.currentTime,dur:a.duration,key:__bio.audioKey,src:a.currentSrc}:null})()")
        check(bool(oa) and oa["key"] == "xiaoxiao/l1-01" and (oa["dur"] or 0) > 1.0 and (not oa["paused"]), "offline: xiaoxiao audio plays from offline pack: %s" % oa)
        page.click('.s-exit[data-act="back"]')
        page.wait_for_timeout(100)
        ctx.set_offline(False)

        check(len(errors) == 0, "no page errors (errors=%s)" % errors[:3])
        ctx.close()
        browser.close()

        print("\n== 8. WebKit 320×568 窄屏 ==")
        wk = p.webkit.launch()
        wctx = wk.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2, is_mobile=True, has_touch=True,
                              user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1")
        wp = wctx.new_page()
        werrors = []
        wp.on("pageerror", lambda e: werrors.append(str(e)))
        wp.goto(URL)
        wp.wait_for_timeout(400)
        no_overflow(wp, "wk home 320")
        wp.screenshot(path=str(SHOTS / "wk_01_home.png"), full_page=True)
        wp.click('[data-act="open-lesson"][data-id="l3"]')
        wp.wait_for_timeout(120)
        no_overflow(wp, "wk lesson l3 320")
        wp.screenshot(path=str(SHOTS / "wk_02_lesson.png"), full_page=True)
        wp.click('[data-act="start-lesson"]')
        wp.wait_for_timeout(150)
        check(wp.locator(".s-phase").inner_text().startswith("新学 1 / 10"), "wk lesson session starts")
        wp.click('.s-top [data-act="speak"]')
        wp.wait_for_timeout(1000)
        wa = wp.evaluate("(()=>{const a=__bio.audio;return a?{dur:a.duration,paused:a.paused,key:__bio.audioKey,err:a.error?a.error.code:null}:null})()")
        check(bool(wa) and (wa["dur"] or 0) > 1.0 and wa["key"] == "xiaoxiao/l3-01", "wk xiaoxiao mp3 decoded: %s" % wa)
        no_overflow(wp, "wk learn card with image 320")
        wp.screenshot(path=str(SHOTS / "wk_03_learn_img.png"), full_page=True)
        # 图片放大
        wp.click(".obs")
        wp.wait_for_timeout(120)
        check(view_name(wp) == 'zoom', "wk click figure -> zoom view")
        zw = wp.evaluate("(()=>{const i=document.querySelector('.zoom-wrap img'); return [i.getBoundingClientRect().width, window.innerWidth];})()")
        check(zw[0] > zw[1] * 1.4, "wk zoom image wider than viewport (%s vs %s)" % (zw[0], zw[1]))
        no_overflow(wp, "wk zoom view 320")
        wp.screenshot(path=str(SHOTS / "wk_04_zoom.png"))
        wp.click('.zoom-bar [data-act="back"]')
        wp.wait_for_timeout(100)
        check(view_name(wp) == 'session', "wk back from zoom to session")
        wp.click('.s-exit[data-act="back"]')
        wp.wait_for_timeout(100)
        # 有图的知识点详情
        wp.click('[data-act="open-item"][data-id="l3-09"]')
        wp.wait_for_timeout(150)
        no_overflow(wp, "wk item l3-09 320")
        wp.screenshot(path=str(SHOTS / "wk_05_item_img.png"), full_page=True)
        wp.click('[data-act="back"]')
        wp.wait_for_timeout(80)
        wp.click('[data-act="back"]')
        wp.wait_for_timeout(80)
        # 种入全学完状态看测验长啥样
        wp.evaluate("""(()=>{const s=__bio.state; for (const id in __bio.ITEM){ if(!s.prog[id]) s.prog[id]={step:0,due:'2099-01-01',learned:'2026-01-01',last:'2026-01-01',reps:1,wrong:0}; } localStorage.setItem('bio8a-v1', JSON.stringify(s)); })()""")
        wp.reload()
        wp.wait_for_timeout(300)
        no_overflow(wp, "wk home all learned 320")
        wp.click('[data-act="open-quizhub"]')
        wp.wait_for_timeout(100)
        no_overflow(wp, "wk quizhub 320")
        wp.screenshot(path=str(SHOTS / "wk_06_quizhub.png"), full_page=True)
        wp.click('[data-act="start-quiz"][data-id="l1"]')
        wp.wait_for_timeout(120)
        no_overflow(wp, "wk quiz 320")
        wp.screenshot(path=str(SHOTS / "wk_07_quiz.png"), full_page=True)
        answer_current(wp, correct=True)
        no_overflow(wp, "wk quiz feedback 320")
        wp.screenshot(path=str(SHOTS / "wk_08_quiz_fb.png"), full_page=True)
        wp.click('[data-act="quit-quiz"]')
        wp.wait_for_timeout(80)
        wp.click('[data-act="back"]')
        wp.wait_for_timeout(80)
        wp.click('[data-act="settings"]')
        wp.wait_for_timeout(100)
        no_overflow(wp, "wk settings 320")
        wp.screenshot(path=str(SHOTS / "wk_09_settings.png"), full_page=True)
        check(len(werrors) == 0, "wk no page errors (errors=%s)" % werrors[:3])
        wctx.close()
        wk.close()

    print("\nRESULT: %d failed" % check.fails)
    sys.exit(1 if check.fails else 0)
finally:
    srv.terminate()
    try:
        srv.wait(timeout=3)
    except Exception:
        srv.kill()
