"""The page in a hidden Chrome: makes a key, opens photos that crypto.py encrypted, checks every state.
Usage: python tests/page_run.py [folder for pictures]. Events and pictures are invented."""
import asyncio
import base64
import datetime as dt
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conftest  # noqa: F401
from activity.crypto import encrypt, key_id, read_public
from activity.pieces import Cutter
from aiohttp import ClientSession, web

ROOT = conftest.ROOT
OUT = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
BAD = []
NOW = dt.datetime.now().astimezone().replace(hour=21, minute=10, second=0, microsecond=0)
DAY0 = NOW.replace(hour=0, minute=0)
PART = int(os.environ.get("PART", 0))  # 1 to 4 can run side by side, 0 is everything
state = {"public": None, "photos": {}, "set": [], "calls": [], "broken": False, "empty": False, "cloud": {"fine": True, "waiting": 0, "sent": 1234000000}}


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
EVENTS = [("613-a", 613, 616, "door", True, 24, "entry"), ("622-g", 622, 742, "check", False, 24, "both"), ("668-b", 668, 670, "motion", False, 20, "both"), ("741-c", 741, 744, "door", False, 30, "both"), ("1049-d", 1049, 1050.5, "door", True, 14, "entry"), ("1104-e", 1104, 1107, "door", False, 26, "both"), ("1246-f", 1246, 1248, "record", True, 1, "entry")]


def info():
    room = lambda e, r: {"entity": e, "room": r}
    return {"key": key_id(state["public"]).hex() if state["public"] else None, "enabled": True, "guard": False, "recording": None, "entities": {**{k: f"switch.general_home_activity_{k}" for k in ("photos", "guard", "record")}, **{k: f"binary_sensor.general_home_activity_{k}" for k in ("recording", "watching")}}, "disk_full": False, "cloud": state["cloud"], "days": 14, "size": 412_000_000, "first": ts(0, -9),
            "home": "input_boolean.home", "door": "binary_sensor.door",
            "cameras": [{"entity": "camera.entry", "id": "entry", "name": "Entry", "rooms": ["Entry"], "closed": None, "failing": False}, {"entity": "camera.up", "id": "up", "name": "Upstairs", "rooms": ["Living Room", "Work Station"], "closed": "binary_sensor.up_closed", "switch": {"entity": "switch.up_privacy", "on": "off"}, "live": "camera.up_stream", "moves": {**{k: f"button.up_{k}" for k in ("left", "right", "up", "down", "in", "out")}, "position": "select.up_position"}, "failing": False}],
            "motion": [room("binary_sensor.living", "Living Room"), room("binary_sensor.desk", "Work Station"), room("binary_sensor.kitchen", "Kitchen"), room("binary_sensor.bathroom", "Bathroom"), room("binary_sensor.entry", "Entry"), room("binary_sensor.bedroom", "Bedroom")],
            "asleep": [room("binary_sensor.bed_asleep", "Bedroom"), room("binary_sensor.sofa_asleep", "Living Room")], "watched": [{"entity": "switch.wyze", "name": "Wyze Camera"}]}


def events(day=0):
    out = []
    for name, a, b, why, home, n, cams in EVENTS:
        photos = [[int((ts(a, day) + (ts(b, day) - ts(a, day)) * k / n) * 1000), "up" if cams == "both" and k % 3 == 2 else "entry"] for k in range(n)]
        out.append({"id": name, "start": ts(a, day), "end": ts(b, day), "reason": why, "home": home, "guard": False, "photos": photos, "video": videos(day) if name == "1104-e" else [], "bytes": 41_300_000 if name == "1104-e" else 0 if name == "1246-f" else n * 130_000})
    if state.get("often"):  # a photo every minute from both cameras, the whole day
        check = next(e for e in out if e["reason"] == "check")
        check |= {"start": ts(1, day), "end": ts(1438, day), "photos": [[int(ts(m, day) * 1000) + (400 if cam == "up" else 0), cam] for m in range(1, 1438) for cam in ("entry", "up")]}
    return out


def usage():
    """The cloud does not answer from 10:20 to 11:30: the disk fills, then it empties while the cloud grows."""
    def row(t, c, d, **r):
        return {"t": ts(t), "c": int(c * 1e6), "d": [int(x * 1e6) for x in d], "r": {k.strip("_").replace("_", "-"): {cam: [int(p * 1e6), int(v * 1e6)] for cam, (p, v) in x.items()} for k, x in r.items()}}
    return {"step": 300, "before": 0, "rows": [row(610, 8, [0, 0], _613_a={"entry": (1, 7)}), row(620, 0, [12, 12]), row(665, 0, [19, 19]), row(690, 6, [19, 13]), row(695, 7, [13, 6]), row(700, 6, [6, 0]), row(740, 11, [0, 0]),
                                               row(1045, 5, [0, 0]), row(1100, 41, [0, 0], _1104_e={"up": (.9, 29), "entry": (1.4, 10)})]}


FILM = {}  # camera: pieces. The invented pictures as a real H.264 video


def film():
    folder = tempfile.mkdtemp()
    for cam, kind in (("entry", "door"), ("up", "up")):
        for k in range(10):
            open(f"{folder}/{kind}{k}.jpg", "wb").write(state["photos"][f"{kind}{k}"])
        out = subprocess.run([shutil.which("ffmpeg"), "-loglevel", "error", "-framerate", "1/2", "-i", f"{folder}/{kind}%d.jpg", "-vf", "scale=640:360,fps=15", "-c:v", "libx264", "-preset", "ultrafast", "-g", "30", "-pix_fmt", "yuv420p", "-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof", "pipe:1"], capture_output=True, check=True).stdout
        FILM[cam] = Cutter().feed(out)


# This event has video of both cameras, with a hole of 10 seconds at the entry, and begins 8 seconds before the door
def videos(day=0):
    at = int(ts(1104, day) * 1000) - 8000
    return [[at + round(p.start * 1000) + (10000 if p.start >= 10 else 0), "entry", round(p.seconds * 1000)] for p in FILM.get("entry", [])] + [[at + 6000 + round(p.start * 1000), "up", round(p.seconds * 1000)] for p in FILM.get("up", [])[:3]]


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
    if kind == "home_activity/usage":
        return web.json_response(usage() if m["start"] >= ts(0) - 60 else {"step": 300, "before": None, "rows": []})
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
    e = next(e for e in events() if e["id"] == event)
    if name.endswith(".hav"):
        ms, cam, long = name.removesuffix(".hav").split("_")
        k = [v[0] for v in e["video"] if v[1] == cam].index(int(ms)); state["pieces"] = state.get("pieces", 0) + 1
        return web.Response(body=encrypt(state["public"], FILM[cam][k].data, f"{event}|{ms}|{cam}|{long}"))
    ms, cam = name.removesuffix(".hap").split("_", 1)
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
const st=(s,a)=>({state:s,attributes:a||{}});window.hassStates={'binary_sensor.up_closed':st('on'),'input_boolean.home':st('on'),...Object.fromEntries(['left','right','up','down','in','out'].map((k)=>['button.up_'+k,st('unknown')])),'select.up_position':st('unknown',{options:['Table']}),'switch.general_home_activity_photos':st('on'),'switch.general_home_activity_guard':st('off'),'switch.general_home_activity_record':st('off'),'binary_sensor.general_home_activity_recording':st('off'),'binary_sensor.general_home_activity_watching':st('off',{failing:[]})};
const cv=document.createElement('canvas');cv.width=1280;cv.height=720;const cx=cv.getContext('2d'),bg=new Image();bg.src='/scene';let fr=0;setInterval(()=>{try{cx.drawImage(bg,0,0,1280,720)}catch(e){}cx.fillStyle='#fff';cx.font='34px sans-serif';cx.fillText('LIVE '+fr++,30,60)},80);
window.L={offers:[],offs:0,peers:[],fail:0};const connection={sendMessagePromise:async(m)=>{if(m.type.endsWith('config')){if(L.fail-->0)throw{message:'no'};return{configuration:{},dataChannel:'data'}}if(m.type.endsWith('/candidate'))L.peers[m.session_id].addIceCandidate(m.candidate)},
subscribeMessage:async(cb,m)=>{const id=L.peers.length,r=new RTCPeerConnection();L.peers.push(r);L.offers.push(m.entity_id);cv.captureStream(12).getTracks().forEach((x)=>r.addTrack(x));r.onicecandidate=(e)=>e.candidate&&cb({type:'candidate',candidate:e.candidate.toJSON()});(async()=>{await r.setRemoteDescription({type:'offer',sdp:m.offer});cb({type:'session',session_id:id});const a=await r.createAnswer();await r.setLocalDescription(a);cb({type:'answer',answer:a.sdp})})();return async()=>{L.offs++;r.close()}}};
window.make=(admin,extra)=>({connection,user:{is_admin:admin},states:{...hassStates,...extra},callWS:async(m)=>{const r=await fetch('/ws',{method:'POST',body:JSON.stringify(m)});const j=await r.json();if(!r.ok)throw j;return j},fetchWithAuth:(u)=>fetch(u),callService:async(d,s,x)=>{await fetch('/call',{method:'POST',body:JSON.stringify([d,s,x])})}});
</script><script type="module">import '/page/page.js';const p=document.createElement('home-activity-page');p.narrow=innerWidth<800;Object.assign(p,{panel:{component_name:'custom',url_path:'home-activity',config:{}},route:{prefix:'/home-activity',path:''}});/* like Home Assistant does */p.hass=make(!location.search.includes('plain'));document.body.append(p);window.p=p;window.q=(s)=>p.shadowRoot.querySelector(s);window.txt=(s)=>(q(s)||{}).textContent;window.key=(k,x)=>document.body.dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true,composed:true,...x}));window.dragOn=(n,x,y)=>{const r=q('.lanes').getBoundingClientRect();q('.lanes').dispatchEvent(new PointerEvent(n,{clientX:r.left+x,clientY:r.top+y,pointerId:1,pointerType:'mouse',bubbles:true}))};</script></body></html>"""


async def main():
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text=PAGE % (NOW.timestamp() * 1000), content_type="text/html"))
    app.router.add_get("/blank", lambda r: web.Response(text="<!DOCTYPE html>", content_type="text/html"))
    app.router.add_get("/scene", lambda r: web.Response(body=state["photos"].get("up5", b""), content_type="image/jpeg"))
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

                async def until(js, name, seconds=6):
                    for _ in range(seconds * 10):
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
                await size(1440, 1000); await go("/blank"); await run(SCENES); check("pictures drawn", len(state["photos"]), 30); film()
                # No key: a user who is no admin, then the owner
                await go("/?plain"); check("no admin: cannot make a key", await run("return !q('[data-k=make]')&&txt('.keybox').includes('administrator')"))
                await go("/"); await shot("key_new", 1440, 1000); await run("q('[data-k=make]').click()"); await until("q('.keybox textarea')", "a new key")
                await run("q('[data-k=use]').click()"); await asyncio.sleep(.2); check("not without the tick", (await run("return txt('.bad')"), state["set"]), ("Save the key first, then tick the box", []))
                await run("q('.bad').hidden=true"); await run("window.keep=q('.keybox textarea').value;q('.keybox textarea').value='home-activity-1.(your key appears here)'"); await shot("key_save", 1440, 1000); text = await run("q('.keybox textarea').value=keep;return keep")
                await run("q('.keybox input').click();q('[data-k=use]').click()"); await until("q('.pic img').naturalWidth", "first photo")
                check("only the public part is sent", (len(state["set"]), sorted(state["set"][0]), text.split(".")[1] in json.dumps(state["set"])), (1, ["public", "type"], False))
                check("the key cannot be read out of the browser", await run("const k=await (await import('/page/keys.js')).saved();return [k.priv.extractable,await crypto.subtle.exportKey('jwk',k.priv).then(()=>'out',()=>'no')]"), [False, 'no']); check("the field is gone", await run("return !q('.keybox textarea')"))
                check("browser add-ons leave the colours", await run("return !!document.querySelector('meta[name=darkreader-lock]')&&getComputedStyle(p).colorScheme==='dark'")); check("photo of the newest event", await run("return [txt('.what'),txt('.cnt'),q('.pic img').naturalWidth]"), ["Started by hand", "0:00 / 0:01", 1280])
                check("door without photos is told", await run("return p.day.list.some((e)=>e.kind==='door'&&e.sub==='Not recorded')")); check("history without reduced data", state["asked"]["minimal_response"], False)
                await run("[...p.shadowRoot.querySelectorAll('.ev.rec')].find((b)=>b.textContent.includes('Nobody home')&&b.textContent.includes('Door')).click()"); await until("txt('.stamp').startsWith('Entry · 18:23:52 · video')&&!q('.pic video').hidden&&q('.pic video').videoWidth===640", "video begins before the door")
                check("what there is", await run("return [txt('.ev.rec.on .b1'),txt('.ev.rec.on .b2'),txt('.cnt'),[...p.shadowRoot.querySelectorAll('.cams button')].map((b)=>b.querySelector('b').textContent+' '+b.querySelector('small').textContent+' '+b.getAttribute('aria-pressed'))]"), ["0:20", "26", "0:00 / 3:01", ["Entry video + photos true", "Upstairs video + photos false", "All cameras the same moment false"]])
                if PART in (0, 1):
                    # The film shows another picture every 2 seconds: compare what is seen with the time that is told
                    seen = "const f=q('.pic video'),c=document.createElement('canvas');c.width=64;c.height=36;const g=c.getContext('2d');g.drawImage(f,0,0,64,36);const d=g.getImageData(0,0,64,36).data;let h=0;for(let i=0;i<d.length;i+=4)h=(h*31+(d[i]>>4)*9+(d[i+1]>>4)*3+(d[i+2]>>4))%1000003;return h"
                    one = await run(seen); await run("return p.player.seek(p.player.t+4500)"); two = await run(seen); await run("return p.player.seek(p.player.range()[0])"); check("a jump shows another picture, and back the first one", (one != two, await run(seen) == one), (True, True))
                    await run("p.player.zoomOut();p.player.speed=1;q('.spd').textContent='1×';q('.play').click()"); await asyncio.sleep(2.2); a = await run("return [p.player.t-p.player.range()[0],q('.pic video').currentTime*1000,!!p.player.run,state=q('.play').getAttribute('aria-label')]"); check("it plays, one second in one second", (1200 < a[0] < 2600, abs(a[0] - a[1]) < 200, a[2], a[3]), (True, True, True, 'Stop'))
                    await run("for(let i=0;i<3;i++)q('.spd').click()"); check("speed", await run("return [txt('.spd'),q('.pic video').playbackRate]"), ["8×", 8]); await until("p.player.t-p.player.range()[0]>21000", "over the hole"); await until("!q('.pic img').hidden&&q('.pic video').hidden", "after the video the photos go on"); await until("!p.player.run", "and it stops at the end"); await run("q('.spd').click()"); check("speed again", await run("return txt('.spd')"), "1×")
                    before = await run("p.player.seek(p.player.range()[0]+9000);return p.at"); await run("q('[data-c=up]').click()"); await until("txt('.stamp').startsWith('Upstairs')&&txt('.stamp').includes('video')", "the other camera"); check("at the same moment", abs(await run("return p.at") - before) < .5); await run("q('[data-c=entry]').click()"); await until("txt('.stamp').startsWith('Entry')", "and back")
                    await run("const r=q('.scrub').getBoundingClientRect(),e=(n)=>q('.scrub').dispatchEvent(new PointerEvent(n,{clientX:r.left+r.width*.5,clientY:r.top+20,pointerId:1,bubbles:true}));e('pointerdown');e('pointerup')"); await until("txt('.cnt').startsWith('1:3')&&txt('.stamp').includes('18:25')&&txt('.stamp').includes('photo')", "the bar"); await run("return p.player.seek(p.player.range()[0]+9000)"); await asyncio.sleep(.6); await shot("computer", 1440, 1000); await shot("computer_full", 1440, 1000, True); await size(1440, 1000)
                    # Keys, zoom, large
                    await run("key('ArrowLeft')"); await asyncio.sleep(.3); check("5 seconds back", await run("return Math.round((p.player.t-p.player.range()[0])/1000)"), 4)
                    tap = "const r=q('.pic').getBoundingClientRect(),e=(n)=>q('.pic').dispatchEvent(new PointerEvent(n,{clientX:r.left+r.width*.5,clientY:r.top+r.height*.5,pointerId:1,bubbles:true}));"
                    await run(tap + "e('pointerdown');e('pointerup');e('pointerdown');e('pointerup')"); check("two taps: closer", await run("return [q('.pic').classList.contains('big'),getComputedStyle(q('.pic video')).transform.startsWith('matrix(3')]"), [True, True]); await run(tap + "e('pointerdown');e('pointerup');e('pointerdown');e('pointerup')"); check("and back", await run("return q('.pic').classList.contains('big')"), False)
                    await run(tap + "e('pointerdown');e('pointerup')"); await until("p.player.run", "one tap plays"); await run("p.player.stop()"); await size(1440, 900); await run("q('.fp').click()"); await asyncio.sleep(.8); await shot("large", 1440, 900)
                    box = "const b=(s)=>{const r=q(s).getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round)};"; seen = "const o=(s)=>+getComputedStyle(q(s)).opacity;"
                    check("the picture has the whole screen", await run(box + "return [b('.pic'),[0,0,innerWidth,innerHeight],q('.fp').hidden]"), [[0, 0, 1440, 900], [0, 0, 1440, 900], True]); check("the day waits behind its button", await run("return q('.day1').offsetHeight"), 0)
                    await until("q('.now').classList.contains('idle')", "the buttons go away"); await asyncio.sleep(.4); check("only the picture is left", await run(seen + "return [o('.ctl'),o('.side'),o('.fx'),o('.stamp')]"), [0, 0, 0, 1]); await shot("large_idle", 1440, 900)
                    touch = "const n=q('.pic'),e=(k,t)=>n.dispatchEvent(new PointerEvent(k,{clientX:700,clientY:400,pointerId:1,pointerType:t,bubbles:true}));"
                    await run(touch + "e('pointerdown','touch');e('pointerup','touch');n.click()"); await asyncio.sleep(.5); check("the first touch only brings them back", await run("return [q('.now').classList.contains('idle'),!!p.player.run]"), [False, False])
                    await run(touch + "e('pointerdown','touch');e('pointerup','touch');n.click()"); await until("p.player.run", "the second plays"); await run("p.player.stop()")
                    await run("key('d')"); await asyncio.sleep(.9); check("the day under the picture", await run(box + "const a=b('.pic'),d=b('.day1');return [Math.abs(a[3]-d[1])<2,d[3]===innerHeight,a[3]>400,q('.lanes svg').getBoundingClientRect().width>1300]"), [True, True, True, True]); await run("p.moved=Date.now()+9e5"); await shot("large_day", 1440, 900)
                    await run("key('h')"); check("the keys are above it", await run("const r=q('.help .card').getBoundingClientRect();return q('.help').contains(p.shadowRoot.elementFromPoint(r.left+20,r.top+20))")); await run("key('Escape')"); check("still large", await run("return p.huge"))
                    await size(390, 844); await run("q('.fd').click();p.moved=Date.now()+9e5"); await asyncio.sleep(.6); off = "return [...p.shadowRoot.querySelectorAll('.ctl button,.fx button,.ov')].filter((x)=>x.offsetWidth).filter((x)=>{const r=x.getBoundingClientRect();return r.left<0||r.right>innerWidth||r.bottom>innerHeight||r.top<0}).map((x)=>x.className)"; check("all buttons on the phone", await run(off), []); await shot("phone_large", 390, 844); await run("q('.fd').click();p.moved=Date.now()+9e5"); await asyncio.sleep(.6); await shot("phone_large_day", 390, 844); await size(844, 390); await asyncio.sleep(.5); await run("q('.fd').click();p.moved=Date.now()+9e5"); await asyncio.sleep(.6); check("and lying", await run(off), []); await shot("phone_lying", 844, 390); await size(1440, 900)
                    await run("q('.fo').click()"); await asyncio.sleep(.5); check("and small again", await run("return [q('.now').classList.contains('all'),q('.day1').offsetHeight>200,q('.fx').hidden,!!document.fullscreenElement,Math.abs(q('.lanes svg').getBoundingClientRect().width-q('.lanes').clientWidth)<2]"), [False, True, True, False, True]); await size(1440, 1000)
                    # The timeline
                    tl = "const s=p.scale;"
                    fit = "const c=q('.ctl').getBoundingClientRect(),b=[...q('.ctl').children].filter((x)=>x.offsetWidth).map((x)=>x.getBoundingClientRect());return b.every((x)=>x.left>=c.left-1&&x.right<=c.right+1)&&b.every((x,i)=>b.every((y,j)=>i>=j||x.right<=y.left+1||y.right<=x.left+1||x.bottom<=y.top+1||y.bottom<=x.top+1))&&!q('.mode').hidden"
                    tight = []
                    for w in (360, 390, 640, 660, 760, 900, 1040, 1060, 1200, 1280, 1366, 1440, 1499, 1500, 1700, 2560, 3440):
                        await size(w, 900); await asyncio.sleep(.1)
                        if not await run(fit): tight.append(w)
                    check("the buttons below the picture never cover anything", tight, [])
                    for w, h in ((1920, 1000), (2560, 1300), (3440, 1300)):
                        await size(w, h); await asyncio.sleep(.5); check(f"{w}: the whole width, the picture and its buttons fit the window", await run("const g=(s)=>q(s).getBoundingClientRect(),o=[...p.shadowRoot.querySelectorAll('.cams button,.plan div,.keep .btn')].map((n)=>n.getBoundingClientRect()),n=g('.now');return [Math.round(g('.r').width)===innerWidth,Math.round(g('.lanes').right)>innerWidth-50,g('.pic').width/g('.pic').height>1.7&&g('.pic').width/g('.pic').height<1.85,g('.ctl').bottom<=innerHeight,g('.pic').width>innerWidth*.4,o.every((b)=>b.right<=n.right&&b.width>=120)]"), [True] * 6); await shot(f"wide_{w}", w, h)
                    await size(1440, 900)
                    await size(1200, 900); await shot("tight", 1200, 900)
                    await size(1440, 1000)
                    check("a track for every camera", await run(tl + "return s.tracks.map((c)=>[c.name,c.clips.length>0])"), [["Entry", True], ["Upstairs", True], ["Wyze Camera", False]]); check("clips stay in and never cover each other", await run(tl + "return s.tracks.every((c)=>c.clips.every((g,i)=>g.left>=s.l-.1&&g.left+g.width<=s.W&&(!i||g.left>=c.clips[i-1].left+c.clips[i-1].width)))")); await until("p.shadowRoot.querySelectorAll('.clip img').length>5", "pictures on the clips")
                    await run("p.shadowRoot.querySelector('.clip.on')||0;key('z')"); check("Z: only this recording", await run("const [a,b]=p.view;return a<p.cur.a&&b>p.cur.b&&b-a<400")); await until("[...p.shadowRoot.querySelectorAll('.clip')].some((n)=>n.querySelectorAll('img').length>0)", "pictures on the zoomed blocks"); await asyncio.sleep(.5); await shot("zoomed", 1440, 1000, True); await size(1440, 1000)
                    x = await run(tl + "const t=p.cur.a+60;dragOn('pointerdown',s.x(t),s.top-8);await new Promise((r)=>setTimeout(r,700));const o=Math.abs(p.player.t/1000-t);dragOn('pointermove',s.x(t+30),s.top-8);await new Promise((r)=>setTimeout(r,700));const z=Math.abs(p.at-t-30);dragOn('pointerup',s.x(t+30),s.top-8);return [o,z,q('.ph').hidden,q('.ph b').textContent.length]"); check("the picture follows the finger", (x[0] < 6, x[1] < 6, x[2], x[3]), (True, True, False, 8))
                    await run("key('z')"); check("Z again: the whole day", await run("return p.view"), None); n = await run("return p.scale.tracks[0].clips.length"); await run("key('+');key('+')"); check("zoom in", await run("const [a,b]=p.view;return Math.round((b-a)/360)/10"), 3.8); a = await run("return p.view[0]"); await run(tl + "const x=s.X(p.view[0]);dragOn('pointerdown',x-60,10);dragOn('pointerup',x-60,10)"); check("the small day moves the view", await run("return p.view[0]") < a); await run("key('-');key('-');key('-')"); check("and out", await run("return p.view"), None)
                    kinds = "return ['video','photo'].map((k)=>p.scale.tracks.flatMap((c)=>c.clips).filter((g)=>g.kind===k).length)"; v = await run(kinds); check("video and photos on the timeline", (v[0], v[1] > 1), (2, True))
                    check("photos are cards with room between them", await run("return p.scale.tracks.every((c)=>c.clips.every((g,i)=>g.kind==='video'||g.width===50&&(!i||g.left-c.clips[i-1].left-c.clips[i-1].width>=4)))"))
                    check("a block is as long as the video", await run("const g=p.scale.tracks[0].clips.find((x)=>x.kind==='video'),V=p.day.list.find((e)=>e.id==='1104-e').event.video.filter((x)=>x[1]==='entry'),l=V[V.length-1];return Math.abs(g.runs.filter((r)=>r.kind==='video').pop().b-(l[0]+l[2])/1000)<.1&&[...p.shadowRoot.querySelectorAll('.clip small')].some((x)=>/^▶ 0:/.test(x.textContent))"))
                    n = await run("return p.films().length"); await run("key('t')"); check("T: only video", await run("return [q('.vf [aria-pressed=true]').textContent,p.player.mode,p.scale.tracks.flatMap((c)=>c.clips).every((g)=>g.kind==='video'),p.films().length,q('.tour').textContent]"), ["Video", "video", True, 1, "Watch the day · 1"])
                    await until("!q('.pic video').hidden&&txt('.stamp').includes('video')", "the video itself, no photo"); await shot("only_video", 1440, 1000, True); await size(1440, 1000); await run("q('.vf [data-v=photo]').click()"); check("only photos", await run("return [p.player.mode,p.scale.tracks.flatMap((c)=>c.clips).every((g)=>g.kind==='photo'),p.films().length]"), ["photo", True, n]); await shot("only_photos", 1440, 1000, True); await size(1440, 1000); await run("key('t')"); check("T: all again", await run("return [p.kind,p.player.mode]"), ["all", "auto"]); check("the same as before", await run(kinds), v)
                    k = await run(tl + "const k=s.tracks[0].clips.findIndex((g)=>g.events.length>1);if(k<0)return -1;p.shadowRoot.querySelector(`.clip[data-t='0'][data-g='${k}']`).click();return k"); check("a pile of recordings opens by a tap", k < 0 or await run("return !!p.view")); await run("p.zoom(0)"); print("   pile", k)
                    words = "const T=[...q('.lanes').querySelectorAll('text.z:not(.st)')].map((n)=>n.textContent);"
                    check("the rooms of a camera stand under it", await run(words + "return T"), ["motion", "Living Room", "Work Station"]); check("other rooms are hidden", await run("return [q('.rm').textContent,q('.lanes').textContent.includes('Kitchen')]"), ["Other rooms", False])
                    check("no room twice", await run("p.rooms=true;p.timeline();const n=q('.lanes svg').textContent.split('Living Room').length-1;p.rooms=false;p.timeline();return n"), 1)
                    await run("q('.rm').click()"); check("rooms", await run("return [q('.rm').getAttribute('aria-pressed'),q('.lanes').textContent.includes('Bathroom')]"), ["true", True]); await run("q('.zm [data-z=in]').click()"); await run("dragOn('pointermove',400,120)"); check("what it was, in words", await run("return q('.tip').classList.contains('on')&&/^\\d\\d:\\d\\d · ./.test(txt('.tip'))")); await run("p.zoom(0);dragOn('pointerleave',0,0)"); await shot("rooms", 1440, 1000, True); await size(1440, 1000); await run("q('.rm').click()")
                    # Keys on the whole page, but not in a field or a dialog of Home Assistant
                    await run("p.pick(p.day.list.find((e)=>e.id==='1104-e'));key('2')"); check("2: the second camera", await run("return p.player.cam"), "up"); await run("key('1')"); await run("return p.player.seek(p.player.range()[0]+5000)"); await run("key('l')"); await asyncio.sleep(.5); check("L plays", await run("return !!p.player.run")); await run("key('l')"); check("L again: faster", await run("return txt('.spd')"), "2×"); await run("key('k')"); check("K stops", await run("return !p.player.run")); a = await run("return p.player.t"); await run("key('j')"); await asyncio.sleep(1.4); await run("key('k')"); check("J goes back", 700 < a - await run("return p.player.t") < 3500); await run("p.pace(1)")
                    await run("const d=document.createElement('input');document.body.append(d);window.t0=p.player.t;d.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true,composed:true}));d.remove();const g=document.createElement('ha-dialog');document.body.append(g);g.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true,composed:true}));g.remove()"); check("not from a field or a dialog", await run("return p.player.t===t0")); await run("key('h')"); check("help", await run("return !q('.help').hidden")); await shot("keys", 1440, 1000); await run("key('Escape')"); check("Escape closes it", await run("return q('.help').hidden")); await run("p.player.seek(p.player.range()[0]);key('ArrowRight',{shiftKey:true})"); await asyncio.sleep(.3); check("Shift: a small step", await run("return Math.round(p.player.t-p.player.range()[0])"), 100)
                if PART in (0, 2):
                    # Video, photos, both
                    check("both by default", await run("return [q('.mode').hidden,q('.mode [aria-pressed=true]').textContent]"), [False, "Auto"]); await run("return p.player.seek(p.player.range()[0]+3000)"); t = await run("return p.player.t"); await run("q('[data-m=photo]').click()"); await until("!q('.pic img').hidden&&q('.pic video').hidden&&txt('.stamp').includes('photo')", "only photos"); check("the same moment", await run("return p.player.t"), t)
                    await run("q('.mode [data-m=video]').click()"); await until("!q('.pic video').hidden", "only video"); await run("return p.player.seek(p.player.range()[1])"); check("no video there: the nearest one", await run("return !q('.pic video').hidden&&!!p.player.film(p.player.t)")); await run("p.player.seek(p.player.range()[0]);p.pace(8);p.player.play()"); await until("!p.player.run", "plays only the video"); check("and ends with it", await run("const v=p.player.track.video,l=v[v.length-1];return p.player.t<=l[0]+l[2]+50"))
                    await go("/"); await until("p.day&&p.scale", "again"); await run("p.pick(p.day.list.find((e)=>e.id==='1104-e'))"); check("the choice stays", await run("return q('.mode [aria-pressed=true]').textContent"), "Video"); await run("p.pick(p.day.list.find((e)=>e.id==='668-b'))"); check("no video at all: photos, no switch", await run("return [q('.mode').hidden,p.player.way]"), [True, "auto"]); await run("p.how('auto')")
                    # The whole day
                    check("how many", await run("return txt('.tour')"), "Watch the day · 6"); await run("key('w');p.pace(8)"); seen = []
                    for _ in range(500):
                        v = await run("return [p.tour,p.cur.id]"); seen += [v[1]] if v[1] not in seen else []
                        if not v[0]: break
                        await asyncio.sleep(.1)
                    check("one after the other, the oldest first", seen, ["613-a", "668-b", "741-c", "1049-d", "1104-e", "1246-f"]); check("then it is over", await run("return [!!p.player.run,txt('.tour')]"), [False, "Watch the day · 6"]); await run("p.pace(1);p.pick(p.day.list.find((e)=>e.id==='1104-e'));p.camera('entry')")
                    # Only motion: the check photos are away, quiet parts are jumped over, photos run evenly
                    check("no check photos in the list", await run("return [q('.om').getAttribute('aria-pressed'),p.shadowRoot.querySelectorAll('.ev.rec').length,p.day.list.some((e)=>e.kind==='check')]"), ["true", 6, True])
                    check("the button looks switched on", await run("return getComputedStyle(q('.om')).backgroundColor"), "rgb(233, 238, 251)")
                    await run("key('m')"); check("M: everything", await run("return [q('.om').getAttribute('aria-pressed'),p.shadowRoot.querySelectorAll('.ev.rec').length,p.player.skip,localStorage.getItem('home-activity-only')]"), ["false", 7, False, "no"]); d = await run("const D=p.shadowRoot.querySelectorAll('.ck');if(!D.length)return 0;D[0].click();return [D.length,p.cur.kind]"); check("check photos are points", bool(d) and d[1] == 'check'); print('   points', d); await run("p.filterBy('video')"); check('no points among video', await run("return p.shadowRoot.querySelectorAll('.ck').length"), 0); await run("p.filterBy('all')")
                    await run("q('.om').click();p.pick(p.day.list.find((e)=>e.kind==='check'))"); check("opened from elsewhere it stays", await run("return [p.cur.kind,p.shadowRoot.querySelectorAll('.ev.rec').length,p.player.busy]"), ["check", 7, None])
                    # Quiet from 40 to 100 seconds of a recording with photos only. The page must not read the day anew meanwhile
                    await run("clearInterval(p.fresh)")
                    await run("p.pick(p.day.list.find((e)=>e.id==='741-c'));p.how('auto');p.pace(1);const a=p.player.range()[0];window.r0=a;p.player.busy=[[a,a+40000],[a+100000,p.player.range()[1]]];window.log=[];window.words=new Set();window.tick=setInterval(()=>{log.push([performance.now(),p.player.t-r0]);words.add(txt('.pill'))},50);p.player.seek(a);p.player.play()")
                    await asyncio.sleep(6.5); got = await run("clearInterval(tick);p.player.stop();const L=log.filter((x)=>x[1]>3000&&x[1]<37000),v=(L[L.length-1][1]-L[0][1])/(L[L.length-1][0]-L[0][0]),jumps=log.slice(1).map((x,i)=>x[1]-log[i][1]);return [v,Math.max(...jumps),log[log.length-1][1],[...words],q('.pill').hidden]"); print("   photos", got)
                    check("photos: ten seconds in one, evenly", 8 < got[0] < 11.5); check("the quiet part is one jump, and is told", (got[1] > 50000, got[2] > 100000, "Photos · 10×" in got[3], any("without motion" in w for w in got[3]), got[4]), (True, True, True, True, True))
                    await run("p.player.seek(r0+60000)"); await run("p.player.play()"); await asyncio.sleep(.8); check("who starts in the quiet part sees it", 61000 < await run("const t=p.player.t-r0;p.player.stop();return t") < 80000)
                    # The day follows the motion: first at the entry, then upstairs, and back only when it is over there
                    await run("p.pick(p.day.list.find((e)=>e.id==='741-c'));window.old=[p.day.moves,localStorage.getItem('home-activity-many')];const a=p.player.range()[0]/1000;window.r0=a*1000;p.day.moves=new Map([['Entry',[[a,a+70]]],['Living Room',[[a+50,a+130]]]]);p.player.many=true;p.player.set(p.cur.event,p.day.door)")
                    await run("window.films0=p.films.bind(p);p.films=()=>[p.cur];p.player.seek(r0);window.log=[];key('w');window.tick=setInterval(()=>log.push([Math.round((p.player.t-r0)/1000),p.player.cam,p.player.wall]),50)"); await until("p.player.t-r0>85000", "the day plays", 20)
                    got = await run("return [log.some((x)=>x[2]),log.filter((x)=>x[0]>5&&x[0]<65).every((x)=>x[1]==='entry'),log.find((x)=>x[1]==='up'),p.player.speed]"); print("   follows", got); check("the camera with motion is large, no jumping while both move", (got[0], got[1], got[2] and 68 < got[2][0] < 80, got[3]), (False, True, True, 1)); await shot("follow", 1440, 1000)
                    await run("p.player.use('entry')"); await asyncio.sleep(1.2); check("chosen by hand it stays", await run("return [p.player.cam,!!p.player.run,p.tour,p.player.follows]"), ["entry", True, True, False])
                    await run("key('w')"); check("stopped", await run("return [p.tour,!!p.player.run]"), [False, False]); await run("clearInterval(tick);p.films=films0;p.day.moves=old[0];p.player.many=!!old[1];p.pick(p.day.list.find((e)=>e.id==='1104-e'));p.camera('entry')")
                    # Take it along
                    saved = base64.b64decode(await run("const f=await p.player.save(true);window.nm=f.name;return await new Promise((ok)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.readAsDataURL(f)})")); file = tempfile.mktemp(suffix=".mp4"); open(file, "wb").write(saved)
                    o = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=nb_read_frames,duration", "-of", "csv=p=0", file], capture_output=True, text=True); check("the saved video", (await run("return nm"), o.stdout.strip().strip(","), o.stderr), (f"home-{NOW:%Y-%m-%d}-182352-entry.mp4", "30.000000,300", "")); check("the saved photo", await run("const f=await p.player.save(false);return [f.type,f.size>5000]"), ["image/jpeg", True])
                    # Photos only
                    await run("p.pick(p.day.list.find((e)=>e.id==='668-b'))"); await asyncio.sleep(.2); check("no video, no button for it", await run("return q('[data-k=video]').hidden")); await run("p.player.use('up')"); await run("return p.player.seek(p.cur.event.photos[5][0])"); check("lost photo is told", await run("return txt('.none').includes('not there any more')"))
                    await run("return p.player.use('entry')"); await run("return p.player.seek(p.cur.event.photos[6][0])"); check("changed photo is refused", await run("return txt('.none').includes('damaged')")); await run("return p.player.seek(p.cur.event.photos[7][0])"); check("the next one is fine", await run("return q('.none').hidden&&!q('.pic img').hidden"))
                    # An event that still goes on gets more photos while it plays. The old photo stays until the next one is ready
                    await run("p.pick(p.day.list.find((e)=>e.id==='1049-d'));window.gone=0;const o=new MutationObserver(()=>{if(!q('.pic img').naturalWidth)gone++});await new Promise(r=>setTimeout(r,300));o.observe(q('.pic'),{childList:true,subtree:true});p.player.speed=4;const e=p.cur.event,all=e.photos;e.photos=all.slice(0,5);q('.play').click();setTimeout(()=>{e.photos=all},300)"); await until("!p.player.run&&p.player.t===p.cur.event.photos[13][0]", "plays the photos that came later too"); check("never an empty picture", await run("return gone"), 0); await run("p.player.speed=1")
                    await run("q('.then').click()"); check("next recording", await run("return p.cur.id"), "1104-e"); await run("q('.was').click()"); check("and the one before", await run("return p.cur.id"), "1049-d")
                    check("movements stand together", await run("return [p.shadowRoot.querySelectorAll('.ev.many').length>0,p.shadowRoot.querySelectorAll('.ev.rec').length]"), [True, 6]); check('the regular photos are one line', await run("const e=p.day.list.find((e)=>e.id==='622-g');return [e.title,e.sub]"), ['Check photos', 'Regular photos']); n = await run("return p.shadowRoot.querySelectorAll('.ev').length"); await run("q('.ev.many').click()"); check("and open by a tap", await run("return p.shadowRoot.querySelectorAll('.ev').length") > n); await run("q('.ev.many').click()")
                    check("while nobody was home", await run("return [...p.shadowRoot.querySelectorAll('.gone button')].map((b)=>b.textContent)"), ["Nobody home 17:35–18:251 recording · door opened 1×", "Nobody home 10:18–12:232 recordings · door opened 1×"])
                    for f, n in (("photo", 6), ("door", 5), ("away", 5)):
                        await run(f"q('[data-f={f}]').click()"); print("   filter", f, await run("return txt('.lh')"))
                        if f == "photo": check("filter photos", await run("return txt('.lh')"), "6 recordings")
                        if f == "door": check("filter doors", await run("return txt('.lh')"), "4 recordings")
                    await run("q('[data-f=all]').click();dragOn('pointerdown',p.scale.x(%f),p.scale.h-3);dragOn('pointerup',p.scale.x(%f),p.scale.h-3)" % (ts(669), ts(669))); check("a click on the day opens the event", await run("return p.cur.id"), "668-b")
                    await run("q('[data-s=record]').click();q('[data-s=guard]').click()"); await asyncio.sleep(.3); check("buttons", [c[2]["entity_id"] for c in state["calls"]], ["switch.general_home_activity_record", "switch.general_home_activity_guard"])
                    await run("p.hass=make(true,{'switch.general_home_activity_record':{state:'on',attributes:{}},'binary_sensor.general_home_activity_watching':{state:'on',attributes:{failing:['camera.entry']}}})"); check("state", await run("return txt('.state')"), "All open cameras record now · no photo from Entry"); await run("p.hass=make(true)")
                    check("nothing runs: no line", await run("return q('.live').hidden")); await run("p.hass=make(true,{'binary_sensor.general_home_activity_recording':{state:'on',attributes:{video:['camera.entry','camera.up']}}})"); check("who films now", await run("return [txt('.live'),q('.live').classList.contains('red'),q('.live').hidden]"), ["Video now: Entry, Upstairs", True, False]); await shot("filming", 1440, 1000)
                    await run("p.hass=make(true,{'binary_sensor.general_home_activity_recording':{state:'on',attributes:{video:[]}}})"); check("photos only", await run("return [txt('.live'),q('.live').classList.contains('red')]"), ["No camera records video now, photos only", False]); await run("p.hass=make(true)")
                    # What was stored: two rows, one scale
                    check("the size of a recording", await run("p.pick(p.day.list.find((e)=>e.id==='1104-e'));return [txt('.why').split(' · ')[2],q('.ev[data-id=\"1104-e\"] .b3').textContent]"), ["41 MB (Upstairs 30 MB, Entry 11 MB)", "41 MB"])
                    hover = "const B=q('.lanes'),r=B.getBoundingClientRect();B.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerType:'mouse',clientX:r.left+p.scale.x(%f),clientY:r.top+p.scale.store[0]+%d}));return txt('.tip')"
                    check("where the megabytes are", await run(hover % (ts(691), 50)), "11:30–11:35 · to the cloud 6.0 MB · on this disk 19 MB, then 13 MB"); check("which cameras loaded", await run(hover % (ts(1102), 10)), "18:20–18:25 · to the cloud 41 MB · on this disk 0 MB · Upstairs: video 29 MB, photos 0.9 MB · Entry: video 10 MB, photos 1.4 MB")
                    check("the rows tell the sum", await run("return [...p.shadowRoot.querySelectorAll('.lanes svg text')].map((t)=>t.textContent).filter((t)=>t.includes('MB')||t==='Cloud'||t==='This disk')"), ["Cloud", "1.2 GB · +84 MB", "This disk", "0 MB"])
                if PART in (0, 3):
                    # All cameras at the same moment
                    await run("p.pick(p.day.list.find((e)=>e.id==='1104-e'))"); await asyncio.sleep(.3); await run("return p.player.seek(p.player.tracks().get('up').video[0][0]+300)"); await run("key('0')")
                    both = "const T=p.player.wl.tiles;"
                    await until(both.replace("const T=", "") .rstrip(";") + ".length===2&&p.player.wl.tiles.every((x)=>!x.v.hidden||x.el.querySelector('img').naturalWidth)", "every camera has a picture"); check("the wall", await run("return [q('.pic .wl').hidden,q('.pic video').hidden,q('.ac').getAttribute('aria-pressed'),getComputedStyle(q('.keep')).display,localStorage.getItem('home-activity-many')]"), [False, True, "true", "none", "1"])
                    check("motion marks its camera only", await run("return [...p.shadowRoot.querySelectorAll('.pic .wt')].map((b)=>[b.dataset.c,b.classList.contains('mo')])"), [["entry", True], ["up", False]])
                    await run("p.pace(1);window.s0=p.player.t;p.player.play()"); await asyncio.sleep(2.5)
                    got = await run(both + "const L=T.filter((x)=>!x.v.hidden);return [p.player.t-s0,L.length,L.map((x)=>Math.abs(x.reel.now-p.player.t))]"); print("   on one clock", got); check("time goes on for all, together", got[0] > 1200 and got[1] >= 1 and max(got[2]) < 600)
                    await run("window.s1=p.player.t;q('.pic .wt[data-c=up]').click()"); await asyncio.sleep(.8); check("a tap makes it large, and it plays on", await run("return [p.player.cam,p.player.wall,!!p.player.run,p.player.t>=s1&&p.player.t<s1+3000,q('.pic .wl').hidden,p.player.wl.tiles.length]"), ["up", False, True, True, True, 0])
                    await run("key('Escape')"); await asyncio.sleep(.4); check("Escape leads back", await run("return [p.player.wall,!!p.player.run]"), [True, True])
                    await run("p.pace(8)"); await until("!p.player.run", "the wall plays to the end", 25); check("the end is the end", await run("return Math.abs(p.player.t-p.player.range()[1])<1500"))
                    await run("p.pace(1);q('.pic .wt').click()"); await run("q('.was').click()"); await run("q('.then').click()"); check("the next recording shows all again", await run("return p.player.wall")); await run("return p.player.view('video')"); check("only video in the wall", await run("return p.player.way")  , "video"); await run("return p.player.view('auto')")
                    # Three cameras, like at home: the free place tells time and motion. The page must not read the day anew meanwhile
                    await run("clearInterval(p.fresh)")
                    await run("window.old=[p.info,p.files.photo.bind(p.files)];p.info={...p.info,cameras:[...p.info.cameras,{entity:'camera.w',id:'w',name:'Wyze Camera',rooms:['Kitchen']}]};p.day.cams.push({id:'w',name:'Wyze Camera',rooms:['Kitchen'],list:[]});p.files.photo=(e,x)=>old[1](e,x[1]==='w'?e.photos.find((y)=>y[1]==='up'):x);const e=p.cur.event;window.e3=e.photos;e.photos=[...e.photos,...e.photos.filter((x)=>x[1]==='up').map((x)=>[x[0],'w',x[2]])].sort((a,b)=>a[0]-b[0]);p.draw()")
                    await run("return p.player.seek(p.player.range()[0]+30000)"); await asyncio.sleep(.8); check("three and a word", await run("return [p.shadowRoot.querySelectorAll('.pic .wt').length,/^\\d\\d:\\d\\d:\\d\\d$/.test(txt('.pic .wi b')),txt('.pic .wi p').length>0]"), [3, True, True]); await size(1440, 1000); await shot("wall", 1440, 1000)
                    await size(390, 844); await asyncio.sleep(.4); await shot("phone_wall", 390, 844); await size(1440, 1000)
                    await run("const e=p.cur.event,W=e.photos.filter((x)=>x[1]==='w'),m=W[Math.floor(W.length/2)];e.photos=e.photos.filter((x)=>x[1]!=='w'||x===m);p.draw();return p.player.seek(p.player.range()[0])"); await asyncio.sleep(.5)
                    label = "return p.player.wl.tiles.find((x)=>x.cam==='w').el.querySelector('.wn').textContent.split(' · ').slice(2).join()"; got = [await run(label)]; await run("return p.player.seek(p.player.range()[1])"); await asyncio.sleep(.5); got.append(await run(label)); print("   far photo", got); check("a far photo tells how far", [got[0].endswith(" later"), got[1].endswith(" earlier")], [True, True])
                    await run("p.cur.event.photos=e3;p.info=old[0];p.files.photo=old[1];p.day.cams.pop();p.draw();key('0')"); await asyncio.sleep(.3); check("0 again: one camera", await run("return [p.player.wall,p.player.wl.tiles.length,localStorage.getItem('home-activity-many')]"), [False, 0, ""])
                    # Cameras one by one, and the live picture
                    await run("p.hass=make(true)"); state["calls"].clear(); check("one switch, one camera that is always on", await run("return [...p.shadowRoot.querySelectorAll('.eye')].map((n)=>[n.querySelector('b').textContent,!!n.querySelector('.sl'),n.classList.contains('on')])"), [["Entry", False, True], ["Upstairs", True, False]])
                    await run("q('.sl').click();q('.sl').click()"); await asyncio.sleep(.2); check("on means: privacy off, asked once", state["calls"], [["switch", "turn_off", {"entity_id": "switch.up_privacy"}]]); check("it waits for the camera", await run("return [q('.sl').classList.contains('wait'),q('.eye:nth-child(2)').classList.contains('on')]"), [True, False])
                    await run("p.hass=make(true,{'binary_sensor.up_closed':{state:'off',attributes:{}}})"); check("the lens is open", await run("return [q('.sl').classList.contains('wait'),q('.eye:nth-child(2)').classList.contains('on')]"), [False, True])
                    state["calls"].clear(); await run("q('.sl').click()"); await asyncio.sleep(.2); check("off means: privacy on", state["calls"], [["switch", "turn_on", {"entity_id": "switch.up_privacy"}]]); await run("p.hass=make(true)"); state["calls"].clear()
                    await run("q('[data-e=live][data-i=\"1\"]').click()"); await asyncio.sleep(.4); check("a closed camera cannot turn", await run("return [...p.shadowRoot.querySelectorAll('.steer button')].every((b)=>b.disabled)")); check("a closed camera is not woken", (await run("return [txt('.off p'),L.offers.length,q('.off .go').hidden,!!p.air.entity]"), state["calls"]), (["Upstairs is off", 0, False, False], [])); await shot("live_off", 1440, 1000)
                    await run("q('.off .go').click()"); await asyncio.sleep(.2); check("its button wakes it", (await run("return [txt('.off p'),q('.off .go').hidden]"), len(state["calls"])), (["Upstairs is starting…", True], 1)); await run("p.hass=make(true,{'binary_sensor.up_closed':{state:'off',attributes:{}}})")
                    await until("q('.tv video').videoWidth>0&&!q('.tv').classList.contains('none1')", "the live picture"); check("the stream of the video camera", await run("return L.offers"), ["camera.up_stream"]); await asyncio.sleep(.6); await shot("live", 1440, 1000)
                    state["calls"].clear(); check("only what this camera can do", await run("return [p.shadowRoot.querySelectorAll('.steer .x').length,txt('.steer .btn'),q('.steer').hidden,!!q('.steer .sl')]"), [6, "Table", False, False])
                    hold = "const b=q('.steer [data-b=\"button.up_left\"]');"; await run(hold + "b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0}));window.dispatchEvent(new PointerEvent('pointerup'));b.dispatchEvent(new MouseEvent('click',{bubbles:true,detail:1}))"); await asyncio.sleep(.7); check("one tap, one step", state["calls"], [["button", "press", {"entity_id": "button.up_left"}]])
                    state["calls"].clear(); await run(hold + "b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0}))"); await asyncio.sleep(1.1); await run("window.dispatchEvent(new PointerEvent('pointerup'))"); n = len(state["calls"]); await asyncio.sleep(.7); check("held it goes on, let go it stops", (n, len(state["calls"])), (3, 3)); state["calls"].clear()
                    await run("q('.steer .btn').click();q('.steer [data-b=\"button.up_in\"]').click()"); await asyncio.sleep(.2); check("position, and a key press", state["calls"], [["select", "select_option", {"entity_id": "select.up_position", "option": "Table"}], ["button", "press", {"entity_id": "button.up_in"}]]); check("the window stays", await run("return q('.air').hidden"), False); state["calls"].clear()
                    await run("key('1')"); await until("L.offers.length===2&&!q('.tv').classList.contains('none1')", "the other camera"); check("nothing to steer", await run("return q('.steer').hidden")); check("no switch: no button", await run("return [L.offers[1],L.offs,q('.sw').hidden,q('.at1 [data-i=\"0\"]').getAttribute('aria-pressed')]"), ["camera.entry", 1, True, "true"])
                    await run("key('2')"); await until("L.offers.length===3&&!q('.tv').classList.contains('none1')", "back"); await run("p.hass=make(true)"); check("switched off meanwhile: the stream ends", await run("return [!!p.air.pc,txt('.off p')]"), [False, "Upstairs is off"]); await run("key('Escape')"); check("closed", await run("return [q('.air').hidden,!!p.air.entity]"), [True, False])
                    await run("L.fail=1;p.watching(p.info.cameras[0])"); await until("L.offers.length===4&&!q('.tv').classList.contains('none1')", "tries again after an error"); await run("p.watching(null)"); await asyncio.sleep(.2); check("nothing stays open", await run("return L.offs"), 4)
                    await size(390, 844); await run("p.hass=make(true,{'binary_sensor.up_closed':{state:'off',attributes:{}}});p.watching(p.info.cameras[1])"); await until("!q('.tv').classList.contains('none1')", "live on the phone"); await asyncio.sleep(.5); check("the page is not wider than the phone", await run("return [innerWidth,document.documentElement.scrollWidth]"), [390, 390]); check("the controls fit", await run("return [...p.shadowRoot.querySelectorAll('.steer button')].every((b)=>b.getBoundingClientRect().right<=innerWidth)")); await shot("phone_live", 390, 844); await run("p.watching(null)"); await shot("phone_eyes", 390, 844); await size(1440, 1000); await run("p.hass=make(true)")
                    await run("L.offers.length=0;L.offs=0;q('[data-e=all]').click()"); await until("L.offers.length===1&&q('.tv .wt video').videoWidth>0&&!q('.tv .wt').classList.contains('dark')", "all live"); check("the closed one is not woken", (await run("return [L.offers,[...p.shadowRoot.querySelectorAll('.tv .wt')].map((b)=>b.querySelector('.ws').textContent)]"), state["calls"][1:]), ([["camera.entry"], ["", "is off"]], []))
                    await run("p.hass=make(true,{'binary_sensor.up_closed':{state:'off',attributes:{}},'binary_sensor.entry':{state:'on',attributes:{}}})"); await until("L.offers.length===2&&[...p.shadowRoot.querySelectorAll('.tv .wt')].every((b)=>!b.classList.contains('dark'))", "both live"); check("all: the switch is there too", await run("return [p.shadowRoot.querySelectorAll('.st1').length,txt('.st1 b'),q('.steer .sl').getAttribute('aria-checked'),q('.steer .x').disabled]"), [1, "Upstairs", "true", False]); check("motion now", await run("return [...p.shadowRoot.querySelectorAll('.tv .wt')].map((b)=>b.classList.contains('mo'))"), [True, False]); await asyncio.sleep(.5); await shot("live_wall", 1440, 1000)
                    await run("q('.tv .wt[data-i=\"1\"]').click()"); await until("L.offers.length===3&&q('.tv .wl').hidden&&!q('.tv').classList.contains('none1')", "one large"); check("the others are closed", await run("return L.offs"), 2); await run("key('0')"); await until("!q('.tv .wl').hidden&&L.offers.length===5", "all again"); await run("key('Escape')"); await asyncio.sleep(.3); check("nothing live is left", await run("return [L.offs,q('.air').hidden]"), [5, True]); await run("p.hass=make(true)")
                    await run("q('.prev').click()"); await until("txt('.list').includes('Nothing here')", "an empty day"); await shot("empty", 1440, 1000); await run("q('.next').click()"); await until("p.day&&p.day.list.length>5", "back to today")
                if PART in (0, 4):
                    # Reload: still open. Lock: gone. The same key again, a wrong one, a damaged one
                    await go("/"); await until("q('.pic img').naturalWidth&&!q('.pic img').hidden", "still open after a reload"); await run("q('.lk').click()"); await until("txt('.pic').includes('Locked')", "locked"); check("the key is gone from the browser", await run("return (await (await import('/page/keys.js')).saved())===undefined"))
                    await go("/"); check("asks for the key again", await run("return txt('.keybox h2')"), "Photos are locked")
                    await run("q('.keybox textarea').value='home-activity-1.abc.def';q('[data-k=paste]').click()"); await until("txt('.bad').includes('not complete')", "damaged key"); await run("const k=await (await import('/page/keys.js')).create();q('.keybox textarea').value=k.text;q('[data-k=paste]').click()"); await until("txt('.bad').includes('another key')", "wrong key")
                    await run("q('[data-k=skip]').click()"); await until("txt('.pic').includes('Locked')||txt('.pic').includes('Not recorded')", "goes on without photos")
                    await size(390, 844); await go("/"); await shot("phone_locked", 390, 844); await run(f"q('.keybox textarea').value='  '+{json.dumps(text)}.replace('.','.\\n')+' ';q('[data-k=paste]').click()"); await until("q('.pic img').naturalWidth&&!q('.pic img').hidden", "a key with line breaks opens"); await run("p.pick(p.day.list.find((e)=>e.id==='1104-e'))"); await run("p.player.stop()"); await asyncio.sleep(.6); await shot("phone", 390, 844, True)
                    state["cloud"] = None; await go("/"); check("without a cloud one row", await run("return [...p.shadowRoot.querySelectorAll('.lanes svg text.n')].map((t)=>t.textContent).slice(-1)"), ["Disk"]); check("foot without a cloud", await run("return txt('.foot')"), "Recordings are kept for 14 days and take 412 MB now")
                    for n, want in ((0, "all of them are in the cloud"), (1, "1 file waits here for the cloud"), (7, "7 files wait here for the cloud")):
                        state["cloud"] = {"fine": not n, "waiting": n, "sent": 1234000000}; await go("/"); await until("txt('.foot').length>9", "foot"); check("foot", await run("return txt('.foot')"), "Recordings are kept for 14 days · " + want + ", 1.2 GB")
                    # A photo a minute: the page stays quick, the motion is still found
                    state["often"] = True; await go("/"); await until("p.day&&q('.lanes svg')", "a day full of photos"); await run("p.motion(false)"); await run("p.pick(p.day.list.find((e)=>e.kind==='check'))"); await asyncio.sleep(1)
                    took = await run("const t=[],m=(f)=>{const a=performance.now();f();t.push(Math.round(performance.now()-a))};m(()=>p.draw());m(()=>{q('.lanes').was='';p.timeline()});m(()=>p.player.bar());return t"); print("   ms: list, timeline, bar", took); check("quick with 2874 photos", max(took) < 150)
                    check("marks share a place", await run("return p.shadowRoot.querySelectorAll('.marks .mp').length<=1001")); check("the photos can be stepped through", await run("const a=p.player.t;p.player.seek(p.player.next(a));await new Promise((r)=>setTimeout(r,600));return p.player.t>a")); await shot("often", 1440, 1000); await shot("often_phone", 390, 844)
                    await run("p.motion(true)"); check("only motion hides them", await run("return p.shown().some((e)=>e.kind==='check'&&e!==p.cur)"), False); state["often"] = False
                    state["cloud"] = None
                    # The key is lost: a new one. The old photo stays closed, a new one opens
                    await size(1440, 1000); await go("/"); await run("q('.lk').click()"); await until("q('.pic').textContent.includes('Locked')", "locked again"); await go("/?plain"); check("no admin: cannot replace the key", await run("return !q('[data-k=lost]')&&!!q('[data-k=paste]')"))
                    await go("/"); await run("q('[data-k=lost]').click()"); await shot("key_lost", 1440, 1000); n = len(state["set"]); check("only a question so far", n, 1); await run("q('[data-k=back]').click()"); check("back", await run("return txt('.keybox h2')"), "Photos are locked")
                    old = state["public"]; await run("q('[data-k=lost]').click();q('[data-k=make]').click()"); await until("q('.keybox textarea')", "the new key"); check("still the old key before the tick", state["public"] == old); await run("q('.keybox input').click();q('[data-k=use]').click()"); await until("q('.pic img').naturalWidth&&!q('.pic img').hidden", "new photos open with the new key"); check("replaced", (len(state["set"]), state["set"][-1].get("replace"), state["public"] != old), (2, True, True))
                    new, state["public"] = state["public"], old; await run("p.files.clear();p.player.close();p.pick(p.day.list.find((e)=>e.id==='741-c'))"); await until("txt('.pic').includes('another key')", "an old photo says so"); state["public"] = new
                    state["broken"] = True; await size(1440, 1000); await cdp("Page.navigate", url=f"http://localhost:{port}/"); await asyncio.sleep(1); check("integration not running", "not running" in (await run("return txt('.state')")))
                check("no errors in the page", errors, []); task.cancel()
    finally:
        proc.terminate(); await proc.wait(); await runner.cleanup()
    print("pictures:", OUT); print("FAILED: " + ", ".join(BAD) if BAD else "all ok")
    return 1 if BAD else 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
