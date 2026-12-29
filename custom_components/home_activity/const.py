"""Names and default values."""
DOMAIN = "home_activity"
FOLDER = "home_activity"

CONF_HOME = "someone_home"
CONF_DOOR = "door"
CONF_ENTRY = "entry_camera"
CONF_AWAY = "away_cameras"
CONF_CLOSED = "lens_closed"
CONF_MOTION = "motion"
CONF_ASLEEP = "asleep"
CONF_WATCHED = "watched"
CONF_DAYS = "keep_days"
CONF_SIZE = "max_size_mb"
CONF_RECORD = "record_minutes"
# {camera: [motion sensors]}. A camera that is not in it reacts to all of them
CONF_ZONES = "zones"
# While everything is watched every camera takes one photo so often, whether something moves or not
CONF_EVERY = "photo_every"
CHECK, CHECK_FIRST, CHECK_AGAIN = "check", 60.0, 60.0
# For a camera without a stream of its own: another camera entity of the same device that has one
CONF_STREAMS = "streams"

# The cloud, all four in entry.data: they are typed once and never shown again
CONF_ENDPOINT = "endpoint"
CONF_BUCKET = "bucket"
CONF_KEY = "access_key_id"
CONF_SECRET = "secret_access_key"

LISTS = (CONF_AWAY, CONF_CLOSED, CONF_MOTION, CONF_ASLEEP, CONF_WATCHED)
DEFAULTS = {CONF_DAYS: 14, CONF_SIZE: 3000, CONF_RECORD: 10, CONF_EVERY: 60}

# Photos stop when less than this is free on the disk
MIN_FREE_MB = 3000
# A watch that is switched off and on again within this time goes on
SAME_WATCH = 120.0
# After its lens opens a camera needs some seconds for the light, in the dark for night vision. A photo would be black
LENS_WAKE = 6.0
# A camera that does not answer in this time gave no photo
PHOTO_TIMEOUT = 10
# A new photo waits this long for the cloud, then it goes to the disk. The queue may be slower
SEND_TIMEOUT = 8
QUEUE_TIMEOUT = 40
# While an event runs, its card on the disk is written at most this often
CARD_EVERY = 15
# The card of the regular photos knows a whole day and gets long. After a cut the cloud tells what is missing
CHECK_CARD_EVERY = 600
# Video may take this part of the space for files that wait, the rest is for photos
VIDEO_PART = 0.7
EVENT_STARTED = "home_activity_started"
EVENT_ENDED = "home_activity_ended"

# What the page needs to find, by the last part of the unique id
ENTITIES = {"photos": "switch", "guard": "switch", "record": "switch", "recording": "binary_sensor", "watching": "binary_sensor"}
