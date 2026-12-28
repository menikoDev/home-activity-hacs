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

# The cloud, all four in entry.data: they are typed once and never shown again
CONF_ENDPOINT = "endpoint"
CONF_BUCKET = "bucket"
CONF_KEY = "access_key_id"
CONF_SECRET = "secret_access_key"

LISTS = (CONF_AWAY, CONF_CLOSED, CONF_MOTION, CONF_ASLEEP, CONF_WATCHED)
DEFAULTS = {CONF_DAYS: 14, CONF_SIZE: 3000, CONF_RECORD: 10}

# Photos stop when less than this is free on the disk
MIN_FREE_MB = 3000
# A camera that does not answer in this time gave no photo
PHOTO_TIMEOUT = 10
# A new photo waits this long for the cloud, then it goes to the disk. The queue may be slower
SEND_TIMEOUT = 8
QUEUE_TIMEOUT = 40
# While an event runs, its card on the disk is written at most this often
CARD_EVERY = 15
EVENT_STARTED = "home_activity_started"
EVENT_ENDED = "home_activity_ended"

# What the page needs to find, by the last part of the unique id
ENTITIES = {"photos": "switch", "guard": "switch", "record": "switch", "recording": "binary_sensor", "watching": "binary_sensor"}
