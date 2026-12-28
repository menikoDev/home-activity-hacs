# Changelog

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
