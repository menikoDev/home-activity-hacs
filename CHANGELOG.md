# Changelog

## [0.11.0] - 2026-12-29

### Added

- How often every camera takes its regular photo is a setting now, from 10 seconds to an hour. It was 10 minutes, without a change it is one minute.

### Changed

- Video does not stop any more when 9 GB are in the cloud. Above 10 GB Cloudflare asks for money. How much is there depends on the days you keep it. The limits for the disk of Home Assistant stay.
- The list of the regular photos is written to the disk every 10 minutes instead of after every photo. After a power cut the cloud tells what is missing.
- The line under Check photos says Regular photos, because the time between them can be changed.

## [0.10.2] - 2026-12-28

### Fixed

- When a recording ended, the video connection to the camera was cut without a word. A camera can take that for somebody still watching and keep its light on. Now it is told.

## [0.10.1] - 2026-12-28

### Changed

- The page takes the whole width of the window. On a large screen the picture is as large as the window is high, the cameras and the list get the rest, and the day goes from edge to edge.

## [0.10.0] - 2026-12-28

### Added

- Full screen shows the picture on all of the screen. The bar, the buttons and the cameras lie over it and go away after three seconds, a movement, a key or a touch brings them back. The first touch only brings them back.
- In full screen the day can stand under the picture (its button, or the key D), so another recording is one tap away. It stays chosen.
- A full screen button in the corner of the picture.

### Fixed

- The list of keys was hidden behind the full screen.

## [0.9.0] - 2026-12-28

### Added

- Only motion, on from the start: playing jumps over the time without motion and tells how long it was, and the check photos are not in the list or on the timeline. One tap or the key M brings everything back. Nothing is deleted. Where the sensors know of no motion in a recording, nothing is jumped over.
- Watch the day shows the camera with motion large. It stays while something moves there and for at least 4 seconds, then the next one takes over. A camera chosen by hand stays until the next recording.
- The timeline has a filter: all, only video, only photos (key T). It stays chosen. What is opened from the timeline plays the same way, and Watch the day takes only the recordings that have it.
- The live window has the controls of every camera that has some: turn, zoom, saved positions and the switch. They are found by themselves: buttons named like pan_left or zoom_in and a list named position on the device of the camera. Held down, an arrow goes on turning.
- A photo that was not taken at the moment shown tells how far away it is, like "19 min later" or "40 s earlier".

### Changed

- Photos play evenly, ten seconds in one, and the picture says so. Before, every photo had the same time, whether 5 or 30 seconds lay between them. A hole of more than 45 seconds is jumped over.
- Watch the day does not set the speed to 4× any more.
- The timeline shows for every camera when that camera really took something, not how long the whole recording was. A strong line is video, a thin one photos. Check photos are single points and no longer stand in one block with a recording.

### Fixed

- Only video: at the end of a video the page waited some seconds and then showed a photo from another time.
- Two cameras that finished a photo of one event at the same moment could leave an error in the log, and its card on the disk was written a little later.

## [0.8.0] - 2026-12-28

### Added

- Two rows in the day: Cloud and This disk. The cloud grows with everything that comes, what came just then is bright. The disk shows only what waits for the cloud: it grows while the cloud does not answer and shrinks with every file that gets there. Both have one scale. The pointer tells how much, and which cameras it was.
- Every recording tells its megabytes, and the open one how much came from which camera. Recordings from before this version know only their whole size.

## [0.7.1] - 2026-12-28

### Fixed

- In an event longer than 5 minutes a camera that saw somebody only later gave photos and no video. Now every camera has 5 minutes of its own, from its first motion and again after a pause of two minutes.

## [0.7.0] - 2026-12-28

### Added

- All cameras together: a tile beside the picture shows every camera of a recording at the same moment, on one clock, with video and photos. Tap a camera and it grows, time and playing go on. The button in the corner, Escape or the key 0 leads back. The page remembers the choice.
- A camera is marked yellow while something moves in a room it watches, like the rooms beside it.
- The live window can show all cameras together as well. A camera that is off stays off.

## [0.6.0] - 2026-12-28

### Changed

- The motion of a room stands right under the camera that watches it, in one block with its pictures. The page takes the rooms from the setting "Sensors and video of every camera"; without sensors there it takes the room the camera stands in. The button Rooms is named Other rooms and shows those without a camera.

### Fixed

- In a window of middle width the buttons below the picture ran over the rooms beside it. The choice between video and photos has its own row there now.

## [0.5.0] - 2026-12-28

### Added

- Every camera can be switched on and off alone, above the recordings: by the privacy switch of its lens or by the switch of its power. The page finds the switch itself. A camera without one says "always on".
- A window with the live picture of a camera, for all cameras whose stream Home Assistant can show. It floats over other windows if the browser can do that. Opening it never wakes a camera that is off, and it records nothing.

### Changed

- The button Cameras is named Allow recording now, because that is what it switches.

### Fixed

- The action `home_activity.report` stopped with an error when another integration had a repair notice whose severity is plain text.
- At high speed the video could stop shortly before a gap and say that it does not load.
- Recordings that share one picture on the timeline are drawn as long as the longest of them, not as the last one.

## [0.4.0] - 2026-12-28

### Added

- One timeline for the whole day, like in a video editor: the day in small, a track with pictures for every camera, one playhead. Zoom with the buttons, with + and −, or with two fingers on a trackpad; move the playhead and the picture follows. The rooms are behind the button Rooms.
- "Watch the day" plays all recordings one after the other.
- Auto, Video or Photos: Auto plays video and fills the time without video with photos. Changing it stays at the same moment.
- Keys work on the whole page, not only after a click into the player: Space, J K L, arrows, 1 to 9 for the cameras, V, W, Z, F. H shows them all.
- The page tells which cameras record video at this moment, with a red dot. A stream that is only kept ready for the seconds before an event is not counted. The sensor Recording has the same list in its attribute `video`.

### Fixed

- The day shows when a camera on a stream address really had power, not that it was always on. Its power switch, chosen under "Switches of cameras", belongs to the camera when its name begins with the name of the camera.
- No black photo right after a lens opened: the first photo waits 6 seconds, until the camera has found its light or night vision. Video does not wait.
- A watch that is switched off and on again within two minutes goes on. Before, the recording that still ran was missing in its numbers.
- Changing the cloud settings no longer leaves a warning about reloading in the log.

## [0.3.0] - 2026-12-28

### Added

- Video, with some seconds from before the event. In pieces of 2 to 4 seconds, each one encrypted and sent to the cloud at once.
- Settings, second step: which motion sensors belong to which camera, and a second entity for its video, for cameras that give photos over Matter and video over RTSP.
- One photo of every camera every 10 minutes while nobody is home or Guard is on, also when nothing moves.
- A new player: one time line with video, photos and the open door, all cameras at the same moment, speed up to 8 times, full screen, a closer look, keys, saving as MP4 or JPG.
- The list shows a small picture of every recording and whether it has video. Movements without a recording stand together. What happened while nobody was home is told on top.
- The address `/home-activity?event=<id>` or `?event=last` opens a recording.
- The action `home_activity.report`: movements, doors, silent sensors and problems of a watch, for a message of your own.
- Above 9 GB in the cloud video stops and photos go on.

### Changed

- "Record now" is back: it records video where the camera gives one, and photos.
- A restart does not end a watch any more, and its beginning is an attribute of the sensor Watching.

## [0.2.2] - 2026-12-28

### Fixed

- Photos of two cameras are no longer mixed. When an event has more than one camera, buttons under the picture choose it, and the other camera opens at the same moment.
- Nothing blinks between two photos: the next one takes the place of the old one when it is ready.
- Playing goes on with the photos that arrive while the event is still running.
- Add-ons that make web pages dark leave the colours of the page alone. They turned the light buttons black.
- Rooms of sensors without an area are found by the name of the area too, for areas that were renamed.

### Changed

- The button "Record now" is called "Photos now": it takes photos, there is no video yet.

## [0.2.1] - 2026-12-28

- The key can be created: inside Home Assistant the form for it stayed empty, and so did the day

## [0.2.0] - 2026-12-28

- Every encrypted photo can go straight to Cloudflare R2. The disk is only a queue for the time the cloud does not answer
- The page shows photos from the disk and from the cloud alike
- Cameras are only numbers in the names of the files
- A sensor for what waits, and notices when the keys are refused or the queue is full

## [0.1.1] - 2026-12-28

- The buttons and the status on the page work with any entity names, also when Home Assistant puts the area in front
- Clearer names for the two camera fields in the settings

## [0.1.0] - 2026-12-28

- Encrypted photos when the entry door opens; while nobody is home, on any movement
- The switches Photos, Guard and Record
- A page with photos, rooms, sleep, doors and cameras of every day
- Limits for days and space, and a sensor for the free space
