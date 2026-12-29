# Home Activity

Video and photos of what happened at home, encrypted before they reach the disk, and a page to look at them. For Home Assistant.

## When it records

| | Entry camera | Other cameras |
|---|---|---|
| Somebody is home | the entry door opens, until 30 seconds after it closes, at most 5 minutes | never |
| Nobody is home, or not known | any movement or the door | any movement or the door |
| **Guard** is on | any movement or the door | any movement or the door |
| **Record** is on | at once, switches itself off after 10 minutes | at once |

A photo every 5 seconds for the first 5 minutes of an event, then every 30 seconds. A camera that sees somebody later, or again after two minutes, has 5 minutes of its own. A pause of two minutes makes a new event. Guard goes off by itself when somebody comes home. Besides, while everything is watched every camera takes one photo every minute (setting **One photo every**), whether something moves or not; these stand together as Check photos. A camera whose lens is covered is not asked. No sound is recorded.

**Megabytes.** Two rows of the day show what came to the cloud and what still waits on this disk, and every recording tells its size.

**Video.** A camera whose stream Home Assistant can open also gives video, exactly as the camera makes it, without converting: for the same first 5 minutes, or the whole time with Record. It is cut into pieces of 2 to 4 seconds and every piece is encrypted and sent at once, so a power cut loses only the last one. While the guard is on, the last 8 seconds stay in memory, so a video begins before the movement. A camera without such a stream gives photos only. If it has RTSP besides, add that as a Generic Camera and choose it in the settings, second step, as the video of the first one. Use 1080p, not 4K: the space in the cloud is small.

**Which sensor for which camera.** In the settings, second step: choose the motion sensors of every camera. Another sensor then does not switch it on. The entry door always does. A camera without a list listens to all of them.

**Cameras.** Above the recordings every camera has its own switch: the privacy switch of its lens, or the switch of its power, chosen in the settings under "Switches of cameras" and named like the camera. On means only that the camera can see; whether it records is a matter of the rules above. **Live** opens a window with the live picture. It never wakes a camera that is off, and it records nothing.

## The key

The page makes a pair of keys in your browser. Home Assistant gets only the public one: it can lock photos, but not open them. The private key is shown once, for your password manager. Without it nobody can open the photos, and nobody can restore it.

Every photo and every piece of video has its own AES-256-GCM key, agreed with ECDH on P-256 and HKDF-SHA256. Event, time and camera are part of the checked data, so a damaged file or one moved to another event is refused. The format is described in `crypto.py`.

If the key is lost, an administrator can make a new one on the page. Older photos stay locked.

What it does not protect: photos are locked, not signed, so whoever can write to the disk could add an invented one; whoever controls Home Assistant can still look through the cameras live, could change the page you type the key into, and sees when events happened and how many photos there are. Times and cameras are not encrypted, only the photos are.

## Space

Photos stay for 14 days and take 3 GB at most, the oldest go first. Both can be changed. Below 3 GB of free disk space no photos are taken and Home Assistant shows a repair notice. The sensor Free Space is there for an earlier warning. The files are in `/media/home_activity`: leave Media out of your backups if these should stay small.

## Copy in the cloud

With Cloudflare R2 every encrypted file goes straight to the cloud. When it does not answer within 8 seconds, the photo goes to the disk and is uploaded later, the oldest first. It leaves the disk only after the cloud has confirmed it. If the power goes in the middle of an event, everything up to the last seconds is already there.

The name is the address, the same on the disk and in the cloud: `2026-12-28/141503-a3f1/1798467303120_c1.hap` is day, event, time and camera. So no list can get lost. Cameras are only numbers, which number is which camera stands in the encrypted `start.hap` and `end.hap` of every event. Cloudflare can see times, sizes and numbers.

Video is `<time>_c1_<length>.hav`. The cloud has no limit here: old recordings go after the days you keep them there. 10 GB are free at Cloudflare, more costs money.

Home Activity never deletes or overwrites in the cloud. Set two rules on the bucket: a lock for as long as you want to be safe from deletion, and a lifecycle rule that deletes one day later than your days here. Then: Settings → Devices & services → Home Activity → ⋮ → Reconfigure. The keys are saved in Home Assistant like the passwords of other integrations, so they are also in its backups. Use a token for this one bucket only.

Photos wait on the disk up to the space set for them. When it is full, new photos stop and the waiting ones stay. The page loads photos through Home Assistant, so the bucket can stay private.

## The page

Video and photos of an event are on one time line. Auto plays video and fills the time without video with photos; Video or Photos shows only one of them. Tap the picture to play, twice to look closer. All cameras shows every camera of the recording at the same moment; tap one to make it large, the button in its corner leads back. A yellow camera has motion in a room it watches. Below is the whole day on one timeline, with a track for every camera and, right under it, the motion in the rooms it watches (its sensors in the settings): move the playhead, zoom, tap a clip to play it, or press Watch the day to see all recordings one after the other, with the camera where something moves large. Photos play ten times faster than it was, video as it was. Only motion jumps over the time without motion and hides the check photos. The key H shows all keys. Save gives an ordinary MP4 or JPG, not encrypted any more. `/home-activity?event=last` opens the newest recording, for links in notifications.

## A report for your messages

The action `home_activity.report` answers with numbers of the last watch, or of any time: movements by room, doors and windows, recordings, sensors and cameras that were silent, connections that were lost, a restart, and new notices of Home Assistant. The wording is up to your automation.

```yaml
- action: home_activity.report
  data:
    entities: [binary_sensor.leak]
    connections: [binary_sensor.internet]
  response_variable: r
- action: notify.send_message
  target: { entity_id: notify.me }
  data:
    message: "{{ r.motion.count }} movements, {{ r.recordings }} recordings, {{ r.lost | count }} sensors to look at"
```

## Installation

HACS → ⋮ → Custom repositories → this address, type Integration. Install, restart, then Settings → Devices & services → Add integration → Home Activity. Afterwards open **Home Activity** in the sidebar over https and create the key.

## Tests

`python -m pytest tests` for the rules, the encryption and the storage. `python tests/page_run.py` opens the page in a hidden Chrome; events and pictures are invented.
