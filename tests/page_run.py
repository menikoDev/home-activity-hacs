"""The page in a hidden Chrome: makes a key, opens photos that crypto.py encrypted, checks every state.
Usage: python tests/page_run.py [folder for pictures]. Events and pictures are invented."""
import asyncio
import base64
import datetime as dt
import json
import os
import socket
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conftest  # noqa: F401
from activity.crypto import encrypt, key_id, read_public
from aiohttp import ClientSession, web

ROOT = conftest.ROOT
OUT = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
BAD = []
NOW = dt.datetime.now().astimezone().replace(hour=21, minute=10, second=0, microsecond=0)
DAY0 = NOW.replace(hour=0, minute=0)
state = {"public": None, "photos": {}, "set": [], "calls": [], "broken": False, "empty": False, "cloud": None}


def check(name, got, want=True):
    ok = got == want
    print("ok  " if ok else "FAIL", name, "" if ok else f"got {got!r}, want {want!r}")
    if not ok:
        BAD.append(name)


def ts(minutes, day=0):
    return (DAY0 + dt.timedelta(days=day, minutes=minutes)).timestamp()


# minutes of the day: sensor, [from, to]
MOTION = {"binary_sensor.living": [(552, 600), (670, 676), (1170, 1268)], "binary_sensor.desk": [(560, 598), (800, 1010)], "binary_sensor.kitchen": [(500, 548), (750, 790), (905, 915), (1110, 1165)],
          "binary_sensor.bathroom": [(476, 498), (1012, 1020)], "binary_sensor.entry": [(605, 616), (668, 669.5), (740, 748), (1044, 1050), (1103, 1108)], "binary_sensor.bedroom": [(455, 475)]}
AWAY, DOOR = [(618, 743), (1055, 1105)], [(613, 615), (741, 743), (1049, 1050), (1104, 1106)]
SLEEP = {"binary_sensor.bed_asleep": [(0, 452, "bed")], "binary_sensor.sofa_asleep": [(95, 430, "floor")]}
EVENTS = [("613-a", 613, 616, "door", True, 24, "entry"), ("668-b", 668, 670, "motion", False, 20, "both"), ("741-c", 741, 744, "door", False, 30, "both"), ("1049-d", 1049, 1050.5, "door", True, 14, "entry"), ("1104-e", 1104, 1107, "door", False, 26, "both"), ("1246-f", 1246, 1248, "record", True, 1, "entry")]


def info():
    room = lambda e, r: {"entity": e, "room": r}
    return {"key": key_id(state["public"]).hex() if state["public"] else None, "enabled": True, "guard": False, "recording": None, "entities": {**{k: f"switch.general_home_activity_{k}" for k in ("photos", "guard", "record")}, **{k: f"binary_sensor.general_home_activity_{k}" for k in ("recording", "watching")}}, "disk_full": False, "cloud": state["cloud"], "days": 14, "size": 412_000_000, "first": ts(0, -9),
            "home": "input_boolean.home", "door": "binary_sensor.door",
            "cameras": [{"entity": "camera.entry", "id": "entry", "name": "Entry", "closed": None, "failing": False}, {"entity": "camera.up", "id": "up", "name": "Upstairs", "closed": "binary_sensor.up_closed", "failing": False}],
            "motion": [room("binary_sensor.living", "Living Room"), room("binary_sensor.desk", "Work Station"), room("binary_sensor.kitchen", "Kitchen"), room("binary_sensor.bathroom", "Bathroom"), room("binary_sensor.entry", "Entry"), room("binary_sensor.bedroom", "Bedroom")],
            "asleep": [room("binary_sensor.bed_asleep", "Bedroom"), room("binary_sensor.sofa_asleep", "Living Room")], "watched": [{"entity": "switch.wyze", "name": "Wyze Camera"}]}


def events(day=0):
    out = []
    for name, a, b, why, home, n, cams in EVENTS:
        photos = [[int((ts(a, day) + (ts(b, day) - ts(a, day)) * k / n) * 1000), "up" if cams == "both" and k % 3 == 2 else "entry"] for k in range(n)]
        out.append({"id": name, "start": ts(a, day), "end": ts(b, day), "reason": why, "home": home, "guard": False, "photos": photos})
    return out


def rows(spans, on="on", off="off", start=None, attrs=None):
    # Like Home Assistant: the first row is the state at the start of the time asked for
    out = [{"s": on if spans and spans[0][0] == 0 else off, "lu": ts(0), "a": {"place": spans[0][2]} if spans and len(spans[0]) > 2 else {}}]
    for span in spans:
        a, b = span[:2]
        out += [{"s": on, "lu": ts(a), "a": {"place": span[2]} if len(span) > 2 else {}}, {"s": off, "lu": ts(b), "a": {}}]
    return out


async def ws(request):
    m = await request.json()
    kind = m["type"]
    if state["broken"]:
        return web.json_response({"code": "unknown", "message": "no answer"}, status=500)
    if kind == "home_activity/info":
        return web.json_response(info())
    if kind == "home_activity/set_key":
        if state["public"] and not m.get("replace"):
            return web.json_response({"code": "other_key", "message": "There is another key already"}, status=500)
        state["public"] = read_public(m["public"])
        state["set"].append(m)
        return web.json_response(info())
    if kind == "home_activity/events":
        return web.json_response([] if state["empty"] or m["start"] < ts(0) - 60 else events())
    if kind == "history/history_during_period":
        state["asked"] = m
        if m["start_time"] < dt.datetime.fromtimestamp(ts(0) - 60, dt.UTC).isoformat():
            return web.json_response({})
        h = {e: rows(s) for e, s in {**MOTION, **SLEEP}.items()}
        h["input_boolean.home"] = rows(AWAY, "off", "on")
        h["binary_sensor.door"] = rows([*DOOR, (900, 901)])
        h["camera.entry"] = rows([(310, 322)], "unavailable", "idle")
        h["binary_sensor.up_closed"] = rows(AWAY, "off", "on")
        h["switch.wyze"] = rows(AWAY)
        return web.json_response(h)
    return web.json_response({"message": "unknown"}, status=500)


async def photo(request):
    event, name = request.match_info["event"], request.match_info["name"]
    ms, cam = name.removesuffix(".hap").split("_", 1)
    e = next(e for e in events() if e["id"] == event)
    k = [str(p[0]) for p in e["photos"]].index(ms)
    if event == "668-b" and k == 5:
        return web.Response(status=404)
    pic = state["photos"][("up" if cam == "up" else "door" if e["reason"] == "door" else "cat") + str(min(9, int(k / len(e["photos"]) * 10)))]
    data = encrypt(state["public"], pic, f"{event}|{ms}|{cam}")
    if event == "668-b" and k == 6:
        data = data[:-3] + b"abc"
    return web.Response(body=data)


async def put(request):
    state["photos"][request.match_info["name"]] = await request.read()
    return web.Response()


async def call(request):
    state["calls"].append(await request.json())
    return web.Response()

SCENES = r"""
const scene=(kind,q)=>{const door=kind==='door',o=door?Math.sin(Math.PI*Math.min(1,q*1.25)):0,w=150-95*o,P=(x,c,s)=>`<g transform="translate(${x} ${300-s*20}) scale(${s})"><circle cy="-118" r="17" fill="#d9b59a"/><path d="M-24-15v-58a24 24 0 0148 0v58z" fill="${c}"/><path d="M-17-18h14V46h-14zM4-18h14V46H4z" fill="#2b3350"/></g>`,cat=(y)=>`<g transform="translate(${170+300*q} ${y})" fill="#4b4036"><ellipse rx="32" ry="14"/><circle cx="33" cy="-13" r="11"/><path d="M25-20l3-13 8 9zM35-23l8-9 2 13zM-30-3q-24-14-18-38l6 1q-2 18 16 28zM-20 8h7v20h-7zM14 8h7v20h-7z"/></g>`,S='<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 640 360">';
if(kind==='up')return S+`<path fill="#c9c3b8" d="M0 0h640v360H0z"/><path fill="#a08a6c" d="M0 230h640v130H0z"/><path fill="#5b7fa8" d="M60 40h120v110H60zM460 40h120v110H460z"/><path fill="#6f7d74" d="M210 170h230v90H210z"/><path fill="#87968c" d="M200 210h250v70H200z"/>${cat(318)}</svg>`;
return S+`<path fill="#8b8f9e" d="M0 0h640v360H0z"/><path fill="#a9adba" d="M90 0h460v270H90z"/><path fill="#7a6a58" d="M90 270h460l90 90H0z"/><path fill="#5d5145" d="M230 285h180l34 60H196z"/><path fill="#23283a" d="M245 60h150v210H245z"/><path fill="#c98f4e" stroke="#8d6231" stroke-width="3" d="M${395-w} ${60+12*o}L395 60v210L${395-w} ${270+22*o}z"/><path fill="#6b7288" d="M112 120h70v150h-70z"/>${door?P(250+120*q,'#4d74b8',1.05+.25*(1-q)):cat(318)}</svg>`};
for(const k of ['door','cat','up'])for(let i=0;i<10;i++){const im=new Image();im.src='data:image/svg+xml,'+encodeURIComponent(scene(k,i/9));await im.decode();const c=document.createElement('canvas');c.width=1280;c.height=720;c.getContext('2d').drawImage(im,0,0);const b=await new Promise((r)=>c.toBlob(r,'image/jpeg',.8));await fetch('/put/'+k+i,{method:'POST',body:b})}
"""
PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>html,body{margin:0;min-height:100%%}</style></head><body><script>
const T0=Date.now();const RealDate=Date;const NOW=%d;window.Date=class extends RealDate{constructor(...a){super(...(a.length?a:[NOW+RealDate.now()-T0]))}static now(){return NOW+RealDate.now()-T0}};
const st=(s,a)=>({state:s,attributes:a||{}});window.hassStates={'input_boolean.home':st('on'),'switch.general_home_activity_photos':st('on'),'switch.general_home_activity_guard':st('off'),'switch.general_home_activity_record':st('off'),'binary_sensor.general_home_activity_recording':st('off'),'binary_sensor.general_home_activity_watching':st('off',{failing:[]})};
window.make=(admin,extra)=>({user:{is_admin:admin},states:{...hassStates,...extra},callWS:async(m)=>{const r=await fetch('/ws',{method:'POST',body:JSON.stringify(m)});const j=await r.json();if(!r.ok)throw j;return j},fetchWithAuth:(u)=>fetch(u),callService:async(d,s,x)=>{await fetch('/call',{method:'POST',body:JSON.stringify([d,s,x])})}});
</script><script type="module">import '/page/page.js';const p=document.createElement('home-activity-page');p.narrow=innerWidth<800;Object.assign(p,{panel:{component_name:'custom',url_path:'home-activity',config:{}},route:{prefix:'/home-activity',path:''}});/* like Home Assistant does */p.hass=make(!location.search.includes('plain'));document.body.append(p);window.p=p;window.q=(s)=>p.shadowRoot.querySelector(s);window.txt=(s)=>(q(s)||{}).textContent;</script></body></html>"""


async def main():
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text=PAGE % (NOW.timestamp() * 1000), content_type="text/html"))
    app.router.add_get("/blank", lambda r: web.Response(text="<!DOCTYPE html>", content_type="text/html"))
    app.router.add_static("/page", os.path.join(conftest.FOLDER, "frontend"))
    app.router.add_post("/ws", ws); app.router.add_post("/call", call); app.router.add_post("/put/{name}", put)
    app.router.add_get("/api/home_activity/photo/{event}/{name}", photo)
    runner = web.AppRunner(app); await runner.setup()
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    await web.SockSite(runner, s).start()
    profile = tempfile.mkdtemp()
    proc = await asyncio.create_subprocess_exec(CHROME, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={profile}", "--no-first-run", "--hide-scrollbars", "about:blank", stderr=asyncio.subprocess.DEVNULL)
    try:
        for _ in range(100):
            await asyncio.sleep(.1)
            if os.path.exists(profile + "/DevToolsActivePort"):
                break
        debug = open(profile + "/DevToolsActivePort").read().split()[0]
        async with ClientSession() as http:
            async with http.put(f"http://127.0.0.1:{debug}/json/new?about:blank") as r:
                url = (await r.json())["webSocketDebuggerUrl"]
            async with http.ws_connect(url, max_msg_size=0) as sock:
                waiting, errors, count = {}, [], [0]

                async def reader():
                    async for m in sock:
                        d = json.loads(m.data)
                        if "id" in d:
                            waiting.pop(d["id"]).set_result(d)
                        elif d["method"] == "Runtime.exceptionThrown":
                            errors.append(d["params"]["exceptionDetails"].get("exception", {}).get("description", "?")[:300])
                task = asyncio.create_task(reader())

                async def cdp(method, **params):
                    count[0] += 1
                    waiting[count[0]] = f = asyncio.get_running_loop().create_future()
                    await sock.send_json({"id": count[0], "method": method, "params": params})
                    return (await asyncio.wait_for(f, 20)).get("result", {})

                async def run(js):
                    r = await cdp("Runtime.evaluate", expression=f"(async()=>{{{js}}})()", awaitPromise=True, returnByValue=True)
                    if "exceptionDetails" in r:
                        raise RuntimeError(r["exceptionDetails"]["exception"].get("description"))
                    return r["result"].get("value")

                async def until(js, name):
                    for _ in range(60):
                        if await run("return !!(" + js + ")"):
                            return
                        await asyncio.sleep(.1)
                    check(name, "never happened")

                async def shot(name, w, h, full=False):
                    if full:
                        h = await run("return Math.ceil(p.getBoundingClientRect().height)")
                        await cdp("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 800); await asyncio.sleep(.5)
                    r = await cdp("Page.captureScreenshot", format="png")
                    open(f"{OUT}/{name}.png", "wb").write(base64.b64decode(r["data"]))
                    check(name + ": nothing wider than the page", await run("return p.shadowRoot.querySelector('.r').scrollWidth<=innerWidth"))

                async def size(w, h):
                    await cdp("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 800)

                async def go(path):
                    await cdp("Page.navigate", url=f"http://localhost:{port}{path}"); await asyncio.sleep(.6)
                    if path != "/blank":
                        await until("window.p&&p.info", "the page starts")
                await cdp("Page.enable"); await cdp("Runtime.enable"); await cdp("Browser.grantPermissions", permissions=["clipboardReadWrite", "clipboardSanitizedWrite"])
                await size(1440, 1000); await go("/blank"); await run(SCENES); check("pictures drawn", len(state["photos"]), 30)
                # No key: a user who is no admin, then the owner
                await go("/?plain"); check("no admin: cannot make a key", await run("return !q('[data-k=make]')&&txt('.keybox').includes('administrator')"))
                await go("/"); await shot("key_new", 1440, 1000); await run("q('[data-k=make]').click()"); await until("q('.keybox textarea')", "a new key")
                await run("q('[data-k=use]').click()"); await asyncio.sleep(.2); check("not without the tick", (await run("return txt('.bad')"), state["set"]), ("Save the key first, then tick the box", []))
                await run("q('.bad').hidden=true"); await run("window.keep=q('.keybox textarea').value;q('.keybox textarea').value='home-activity-1.(your key appears here)'"); await shot("key_save", 1440, 1000); text = await run("q('.keybox textarea').value=keep;return keep")
                await run("q('.keybox input').click();q('[data-k=use]').click()"); await until("q('.pic img')&&q('.pic img').naturalWidth", "first photo")
                check("only the public part is sent", (len(state["set"]), sorted(state["set"][0]), text.split(".")[1] in json.dumps(state["set"])), (1, ["public", "type"], False))
                check("the key cannot be read out of the browser", await run("const k=await (await import('/page/keys.js')).saved();return [k.priv.extractable,await crypto.subtle.exportKey('jwk',k.priv).then(()=>'out',()=>'no')]"), [False, 'no']); check("the field is gone", await run("return !q('.keybox textarea')"))
                check("browser add-ons leave the colours", await run("return !!document.querySelector('meta[name=darkreader-lock]')&&getComputedStyle(p).colorScheme==='dark'")); check("photo of the newest event", await run("return [txt('.what'),txt('.cnt'),q('.pic img').naturalWidth]"), ["Started by hand", "1 / 1", 1280])
                check("door without photos is told", await run("return p.day.list.some((e)=>e.kind==='door'&&e.sub==='No photos')")); check("history without reduced data", state["asked"]["minimal_response"], False)
                await run("[...p.shadowRoot.querySelectorAll('.ev')].find((b)=>b.textContent.includes('Nobody home')&&b.textContent.includes('Door')).click()"); await until("txt('.stamp').startsWith('Entry · 18:24')", "event by a click")
                await run("q('.pos').value=12;q('.pos').dispatchEvent(new Event('input'))"); await until("txt('.cnt')==='13 / 18'&&txt('.stamp').startsWith('Entry · 18:26')", "slider"); await asyncio.sleep(.3); await shot("computer", 1440, 1000); await shot("computer_full", 1440, 1000, True); await size(1440, 1000)
                await run("p.pick(p.day.list.find((e)=>e.id==='668-b'))"); await run("q('.pos').value=5;q('.pos').dispatchEvent(new Event('input'))"); await asyncio.sleep(.2); check("two cameras, one shown", await run("return [...p.shadowRoot.querySelectorAll('.cams button')].map((b)=>b.textContent+b.getAttribute('aria-pressed'))"), ["Entry 14true", "Upstairs 6false"]); check("count of one camera", await run("return txt('.cnt')"), "6 / 14")
                before = await run("return p.at"); await run("q('[data-c=up]').click()"); await until("txt('.stamp').startsWith('Upstairs')", "the other camera"); check("at the same moment", abs(await run("return p.at") - before) < 13); check("its own count", await run("return txt('.cnt').endsWith('/ 6')"))
                await run("q('.pos').value=1;q('.pos').dispatchEvent(new Event('input'))"); await until("txt('.pic').includes('not there any more')", "lost photo is told")
                await run("q('[data-c=entry]').click();q('.pos').value=4;q('.pos').dispatchEvent(new Event('input'))"); await until("txt('.pic').includes('damaged')", "changed photo is refused"); await run("q('.pos').value=5;q('.pos').dispatchEvent(new Event('input'))"); await until("q('.pic img')", "the next one is fine")
                await run("p.pick(p.day.list.find((e)=>e.id==='1049-d'));q('.play').click()"); await until("txt('.cnt')==='14 / 14'&&!p.run", "plays to the end and stops")
                # An event that still goes on gets more photos while it plays. The old photo stays until the next one is ready
                await run("window.gone=0;const o=new MutationObserver(()=>{if(!q('.pic img')||!q('.pic img').naturalWidth)gone++});o.observe(q('.pic'),{childList:true,subtree:true});const e=p.cur.event,all=e.photos;e.photos=all.slice(0,5);q('.play').click();setTimeout(()=>{e.photos=all},500)"); await until("txt('.cnt')==='14 / 14'&&!p.run", "plays the photos that came later too"); check("never an empty picture", await run("return gone"), 0)
                for f, n in (("photo", 6), ("door", 5), ("away", 5)):
                    await run(f"q('[data-f={f}]').click()"); print("   filter", f, await run("return txt('.lh')"))
                    if f == "photo": check("filter photos", await run("return txt('.lh')"), "6 events")
                    if f == "door": check("filter doors", await run("return txt('.lh')"), "5 events")
                await run("q('[data-f=all]').click();const r=q('.lanes').getBoundingClientRect();q('.lanes').dispatchEvent(new MouseEvent('click',{clientX:r.left+p.scale.x(%f)}))" % ts(669)); check("a click on the day opens the event", await run("return p.cur.id"), "668-b")
                await run("q('[data-s=record]').click();q('[data-s=guard]').click()"); await asyncio.sleep(.3); check("buttons", [c[2]["entity_id"] for c in state["calls"]], ["switch.general_home_activity_record", "switch.general_home_activity_guard"])
                await run("p.hass=make(true,{'switch.general_home_activity_record':{state:'on',attributes:{}},'binary_sensor.general_home_activity_watching':{state:'on',attributes:{failing:['camera.entry']}}})"); check("state", await run("return txt('.state')"), "All open cameras take photos now · no photo from Entry"); await run("p.hass=make(true)")
                await run("q('.prev').click()"); await until("txt('.list').includes('Nothing here')", "an empty day"); await shot("empty", 1440, 1000); await run("q('.next').click()"); await until("p.day&&p.day.list.length>5", "back to today")
                # Reload: still open. Lock: gone. The same key again, a wrong one, a damaged one
                await go("/"); await until("q('.pic img')", "still open after a reload"); await run("q('.lk').click()"); await until("txt('.pic').includes('locked')", "locked"); check("the key is gone from the browser", await run("return (await (await import('/page/keys.js')).saved())===undefined"))
                await go("/"); check("asks for the key again", await run("return txt('.keybox h2')"), "Photos are locked")
                await run("q('.keybox textarea').value='home-activity-1.abc.def';q('[data-k=paste]').click()"); await until("txt('.bad').includes('not complete')", "damaged key"); await run("const k=await (await import('/page/keys.js')).create();q('.keybox textarea').value=k.text;q('[data-k=paste]').click()"); await until("txt('.bad').includes('another key')", "wrong key")
                await run("q('[data-k=skip]').click()"); await until("txt('.pic').includes('photos, locked')||txt('.pic').includes('No photos')", "goes on without photos")
                await size(390, 844); await go("/"); await shot("phone_locked", 390, 844); await run(f"q('.keybox textarea').value='  '+{json.dumps(text)}.replace('.','.\\n')+' ';q('[data-k=paste]').click()"); await until("q('.pic img')", "a key with line breaks opens"); await run("p.pick(p.day.list.find((e)=>e.id==='741-c'))"); await run("q('.pos').value=9;q('.pos').dispatchEvent(new Event('input'))"); await asyncio.sleep(.6); await shot("phone", 390, 844, True)
                await go("/"); check("foot without a cloud", await run("return txt('.foot')"), "Photos are kept for 14 days and take 412 MB now")
                for n, want in ((0, "all of them are in the cloud"), (1, "1 file waits here for the cloud"), (7, "7 files wait here for the cloud")):
                    state["cloud"] = {"fine": not n, "waiting": n}; await go("/"); await until("txt('.foot').length>9", "foot"); check("foot", await run("return txt('.foot')"), "Photos are kept for 14 days · " + want)
                state["cloud"] = None
                # The key is lost: a new one. The old photo stays closed, a new one opens
                await size(1440, 1000); await go("/"); await run("q('.lk').click()"); await until("q('.pic').textContent.includes('locked')", "locked again"); await go("/?plain"); check("no admin: cannot replace the key", await run("return !q('[data-k=lost]')&&!!q('[data-k=paste]')"))
                await go("/"); await run("q('[data-k=lost]').click()"); await shot("key_lost", 1440, 1000); n = len(state["set"]); check("only a question so far", n, 1); await run("q('[data-k=back]').click()"); check("back", await run("return txt('.keybox h2')"), "Photos are locked")
                old = state["public"]; await run("q('[data-k=lost]').click();q('[data-k=make]').click()"); await until("q('.keybox textarea')", "the new key"); check("still the old key before the tick", state["public"] == old); await run("q('.keybox input').click();q('[data-k=use]').click()"); await until("q('.pic img')", "new photos open with the new key"); check("replaced", (len(state["set"]), state["set"][-1].get("replace"), state["public"] != old), (2, True, True))
                new, state["public"] = state["public"], old; await run("p.photos.clear();p.pick(p.day.list.find((e)=>e.id==='741-c'))"); await until("txt('.pic').includes('another key')", "an old photo says so"); state["public"] = new
                state["broken"] = True; await size(1440, 1000); await cdp("Page.navigate", url=f"http://localhost:{port}/"); await asyncio.sleep(1); check("integration not running", "not running" in (await run("return txt('.state')")))
                check("no errors in the page", errors, []); task.cancel()
    finally:
        proc.terminate(); await proc.wait(); await runner.cleanup()
    print("pictures:", OUT); print("FAILED: " + ", ".join(BAD) if BAD else "all ok")
    return 1 if BAD else 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
