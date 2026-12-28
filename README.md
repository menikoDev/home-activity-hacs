# Home Activity

Photos of what happened at home, encrypted before they reach the disk, and a page to look at them. For Home Assistant.

## When photos are taken

| | Entry camera | Other cameras |
|---|---|---|
| Somebody is home | the entry door opens, until 30 seconds after it closes, at most 5 minutes | never |
| Nobody is home, or not known | any movement or the door | any movement or the door |
| **Guard** is on | any movement or the door | any movement or the door |
| **Record** is on | at once, switches itself off after 10 minutes | at once |

A photo every 5 seconds for the first 5 minutes of an event, then every 30 seconds. A pause of two minutes makes a new event. Guard goes off by itself when somebody comes home. A camera whose lens is covered is not asked. Photos only: no video, no sound.

## The key

The page makes a pair of keys in your browser. Home Assistant gets only the public one: it can lock photos, but not open them. The private key is shown once, for your password manager. Without it nobody can open the photos, and nobody can restore it.

Every photo has its own AES-256-GCM key, agreed with ECDH on P-256 and HKDF-SHA256. Event, time and camera are part of the checked data, so a damaged file or one moved to another event is refused. The format is described in `crypto.py`.

If the key is lost, an administrator can make a new one on the page. Older photos stay locked.

What it does not protect: photos are locked, not signed, so whoever can write to the disk could add an invented one; whoever controls Home Assistant can still look through the cameras live, could change the page you type the key into, and sees when events happened and how many photos there are. Times and cameras are not encrypted, only the photos are.

## Space

Photos stay for 14 days and take 3 GB at most, the oldest go first. Both can be changed. Below 3 GB of free disk space no photos are taken and Home Assistant shows a repair notice. `sensor.home_activity_free_space` is there for an earlier warning. The files are in `/media/home_activity`: leave Media out of your backups if these should stay small.

## Installation

HACS → ⋮ → Custom repositories → this address, type Integration. Install, restart, then Settings → Devices & services → Add integration → Home Activity. Afterwards open **Home Activity** in the sidebar over https and create the key.

## Tests

`python -m pytest tests` for the rules, the encryption and the storage. `python tests/page_run.py` opens the page in a hidden Chrome; events and pictures are invented.
