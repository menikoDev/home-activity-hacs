# Changelog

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
