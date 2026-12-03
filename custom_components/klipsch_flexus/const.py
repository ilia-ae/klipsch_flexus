"""Constants for Klipsch Flexus integration."""

from homeassistant.const import UnitOfTime

DOMAIN = "klipsch_flexus"
SCAN_INTERVAL_SECONDS = 15
SCAN_INTERVAL_STANDBY = 60  # slower polling when soundbar is in standby
CONF_SCAN_INTERVAL = "scan_interval"
# Optional manual override for the device MAC used to derive the write-auth
# credential (2026 firmware). Normally auto-detected; only needed if detection
# fails (e.g. eureka_info reports 00:00:00:00:00:00 and the MAC isn't otherwise
# discoverable on the network).
CONF_DEVICE_MAC = "device_mac"
# Read the wireless speakers' link state on every poll (one request) instead of
# only after setup and on the "Read wireless speakers" button. Off by default.
CONF_MONITOR_SPEAKERS = "monitor_speakers"
# Volume up/down step on the device's 0..volume_max scale (2 = ~5% of 50, the
# behaviour before this option existed).
CONF_VOLUME_STEP = "volume_step"
DEFAULT_VOLUME_STEP = 2

# API timeouts (seconds) — soundbar is single-threaded and slow
API_TIMEOUT_READ = 8
API_TIMEOUT_WRITE = 10
API_TIMEOUT_POWER = 15  # device needs time to wake up

# Retry settings
API_RETRIES = 2
API_RETRY_DELAY = 0.5  # seconds between retries

# Delay before refresh after command (let device process)
COMMAND_REFRESH_DELAY = 1.0

# How long an optimistically-applied value shields itself from being reverted by
# a full poll that races the device actually applying the write. Comfortably
# covers COMMAND_REFRESH_DELAY plus the slow device's settle time; after it the
# polled device value takes over again (so external changes aren't masked for long).
OPTIMISTIC_TTL = 5.0

# Master volume scale. Flexus soundbars expose ``player:volume`` as 0..50 (not a
# percentage); the real maximum is read from the node's ``edit`` metadata on the
# first full poll and this is only the fallback (issue #22).
VOLUME_MAX_DEFAULT = 50
VOLUME_MAX_PROBE_TRIES = 3  # stop probing if the firmware never reports it

# A poll that started less than this after a write may have read the pre-write
# value (COMMAND_REFRESH_DELAY plus the device's settle time), so the optimistic
# value wins over it however long the poll takes (see KlipschAPI.note_cached).
OPTIMISTIC_SETTLE = 2.0
# Consecutive transport errors (timeouts / refused connections) that abort a full
# poll and report the device offline instead of waiting out every remaining read.
POLL_MAX_TRANSPORT_ERRORS = 2
# Eager write-auth probes that end without an answer before giving up on eager
# resolution (e.g. firmware without the HTTPS endpoint); a 401 still resolves lazily.
EAGER_AUTH_MAX_ATTEMPTS = 3

# API paths
API_PATHS = {
    "volume": "player:volume",
    "mute": "settings:/mediaPlayer/mute",
    "input": "cinema:/external/physicalAudioInput",
    "mode": "settings:/cinema/postProcessorMode",
    "night": "cinema:/nightMode",
    "dialog": "settings:/cinema/dialogMode",
    "bass": "cinema:cinemaBass",
    "mid": "cinema:cinemaMid",
    "treble": "cinema:cinemaTreble",
    "power": "powermanager:target",
    "power_req": "powermanager:targetRequest",
    "decoder": "cinema:/audioDecoder",
    "eq_preset": "settings:/cinema/dsp/cinemaEqPreset",
    "dirac": "dirac:/activeFilter",
    "sub_wired": "settings:/cinema/dsp/wiredSubwooferVolume",
    "sub_wireless": "settings:/cinema/dsp/wirelessSubwoofersVolume",
    # Surround channel levels (Dolby Atmos)
    "back_height": "settings:/cinema/dsp/backHeightVolume",
    "back_left": "settings:/cinema/dsp/backLeftVolume",
    "back_right": "settings:/cinema/dsp/backRightVolume",
    "front_height": "settings:/cinema/dsp/frontHeightVolume",
    "side_left": "settings:/cinema/dsp/sideLeftVolume",
    "side_right": "settings:/cinema/dsp/sideRightVolume",
    "player": "player:player/data",
    "player_control": "player:player/control",
    # --- additional settings (v2.5.7) ---
    "auto_lipsync": "settings:/cinema/dsp/autoLipSyncDelayEnabled",
    "eq_bypass": "settings:/cinema/eqBypass",
    "auto_power": "settings:/cinema/automaticOperation",
    "ui_sounds": "settings:/cinema/audioEffectsEnabled",
    "extra_modes": "settings:/cinema/extraPostProcessorModesEnabled",
    "ble_pair": "settings:/cinema/bleRcAutoPairEnabled",
    "ota_updates": "settings:/cinema/otaUpdateEnabled",
    "lipsync_delay": "settings:/cinema/dsp/manualLipSyncDelay",
    "sub_wired_delay": "settings:/cinema/dsp/wiredSubwooferDelay",
    "sub_wireless_delay": "settings:/cinema/dsp/wirelessSubwooferDelay",
    "surround_delay": "settings:/cinema/dsp/wirelessSurroundDelay",
    "led_mode": "settings:/cinema/ledMode",
    "operating_mode": "settings:/cinema/operatingMode",
    "speaker_test": "settings:/cinema/speakerTestMode",
    # --- other namespaces (v2.5.9) ---
    "balance": "settings:/mediaPlayer/balance",
    "loudness": "settings:/mediaPlayer/loudness",
    "do_not_disturb": "settings:/system/doNotDisturb",
    "auto_standby": "settings:/system/autoStandby",
    "idle_timeout": "settings:/system/maxIdleTime",
    # Device-reported wired MAC — the exact credential for write-signing (auth-free read)
    "primary_mac": "settings:/system/primaryMacAddress",
}

# Toggle settings exposed as switches — (key, icon). Some are config-category.
SWITCHES = [
    ("auto_lipsync", "mdi:sync"),
    ("eq_bypass", "mdi:equalizer-outline"),
    ("auto_power", "mdi:power-settings"),
    ("ui_sounds", "mdi:bullhorn-outline"),
    ("extra_modes", "mdi:surround-sound"),
    ("ble_pair", "mdi:bluetooth-audio"),
    ("ota_updates", "mdi:cloud-download-outline"),
    # other namespaces (v2.5.9) — these accept writes even in standby
    ("loudness", "mdi:volume-vibrate"),
    ("do_not_disturb", "mdi:minus-circle-outline"),
    ("auto_standby", "mdi:power-sleep"),
]

# Writable settings numbers — (key, icon, unit, min, max, step, value-type, mode).
# Ranges and units follow each node's ``edit`` / ``valueUnit`` metadata on the device.
# Speaker delays are auto-calibrated (device rejects writes) and are read-only below.
CONFIG_NUMBERS = [
    ("lipsync_delay", "mdi:av-timer", UnitOfTime.MILLISECONDS, 0, 500, 1, "i32_", "box"),
    ("balance", "mdi:scale-balance", "dB", -10, 10, 0.5, "double_", "slider"),
]

# Idle timeout (settings:/system/maxIdleTime) is an enum on the device, not a free
# number: option (translation key) → seconds, as listed by maxIdleTimeValues.
IDLE_TIMEOUTS = {"off": 0, "5_min": 300, "10_min": 600, "15_min": 900, "30_min": 1800}

# Read-only info sensors — (key, icon, unit). Settings that are not user-modifiable
# or unsafe to control (operating/retail mode, speaker test, auto-calibrated delays).
INFO_SENSORS = [
    ("operating_mode", "mdi:cog", None),
    ("speaker_test", "mdi:speaker-multiple", None),
    ("sub_wired_delay", "mdi:timer-outline", UnitOfTime.MICROSECONDS),
    ("sub_wireless_delay", "mdi:timer-outline", UnitOfTime.MICROSECONDS),
    ("surround_delay", "mdi:timer-outline", UnitOfTime.MICROSECONDS),
]

# LED brightness options. The field accepts free strings, but only these two
# change the LED on a CORE 300 (verified on the device: "normal" = High and
# "dim" = Low in the Klipsch app; "bright" is accepted but has no effect).
LED_MODES = ["dim", "normal"]

# Channel levels — surround speakers, subwoofers, then tone controls
# Display names are handled by translations (entity.number.<key>.name)
CHANNEL_LEVEL_RANGE = (-6, 6)  # dB, step 1 — surround channels and tone
# Per-key exceptions to CHANNEL_LEVEL_RANGE (device edit metadata: subwoofers -12..+6)
CHANNEL_LEVEL_RANGES = {"sub_wired": (-12, 6), "sub_wireless": (-12, 6)}
CHANNEL_LEVELS = [
    # Surround channels (Dolby Atmos)
    ("back_height", "mdi:speaker"),
    ("back_left", "mdi:speaker"),
    ("back_right", "mdi:speaker"),
    ("front_height", "mdi:speaker"),
    ("side_left", "mdi:speaker"),
    ("side_right", "mdi:speaker"),
    # Subwoofers
    ("sub_wired", "mdi:speaker-wireless"),
    ("sub_wireless", "mdi:speaker-wireless"),
    # Tone
    ("bass", "mdi:sine-wave"),
    ("mid", "mdi:tune"),
    ("treble", "mdi:music-clef-treble"),
]

# Input enum (cinema:/external/physicalAudioInput/inputs) → display names. Covers
# every value the device can report, so the active input always has a name.
SOURCES = {
    "hdmiarc": "TV ARC",
    "hdmi1": "HDMI",
    "spdif": "SPDIF",
    "bluetooth": "Bluetooth",
    "usbdevice": "USB",
    "googlecast": "Google Cast",
    "spotify": "Spotify Connect",
    "tidal": "TIDAL Connect",
    "qplay": "QPlay",
    "dirac": "Dirac",
}
# Inputs a user can switch to from HA (the media player's source list). Spotify /
# TIDAL / QPlay are entered by their streaming apps and "dirac" by room calibration;
# USB stays out until switching to it is confirmed on a device.
SELECTABLE_SOURCES = ["hdmiarc", "hdmi1", "spdif", "bluetooth", "googlecast"]
SOURCES_REVERSE = {v: k for k, v in SOURCES.items()}

# Sound modes
SOUND_MODES = ["movie", "music", "game", "sport", "night", "direct", "surround", "stereo"]

# Night mode (translation keys; display names via translations)
NIGHT_MODES = ["off", "night_mode_1"]
# Mapping: translation key → API value
NIGHT_MODE_TO_API = {"night_mode_1": "nightMode_1", "off": "off"}
NIGHT_MODE_FROM_API = {v: k for k, v in NIGHT_MODE_TO_API.items()}

# Dialog mode (raw API keys; display names via translations)
DIALOG_MODES = ["off", "dialog_1", "dialog_2", "dialog_3"]

# EQ Presets
EQ_PRESETS = ["flat", "bass", "rock", "vocal"]
# Reported (never written) once bass/mid/treble change or a curve is set in the app
EQ_PRESET_CUSTOM = "custom"

# Dirac filters (discovered dynamically, but defaults)
DIRAC_OFF = -1

# Wireless speakers (Flexus SUB / SURR), as the Klipsch Connect app reads them.
# cinema:peripherals lists speaker groups: {"id": n, "con": "1,0", "ver": "4.6,0.0",
# "m": "1072557,0"}, one comma-separated value per slot of the group: connected
# (1/0), wireless receiver (RX) version and model number. Group 1 = surrounds
# (left, right), group 2 = wireless subwoofers (1, 2). A speaker that loses its
# link reads like an empty slot (con 0, ver 0.0, m 0), so a slot gets a device
# once it is seen linked and keeps it. Group 3 (one slot) is not identified yet
# (maybe the wired sub output) and only goes to diagnostics.
PERIPHERALS_PATH = "cinema:peripherals"
# slot → (group id, index in the group, hostlink node prefix, model name)
SPEAKER_SLOTS = {
    "surround_left": (1, 0, "surLeft", "Flexus Surround"),
    "surround_right": (1, 1, "surRight", "Flexus Surround"),
    "sub_1": (2, 0, "sub1", "Flexus Subwoofer"),
    "sub_2": (2, 1, "sub2", "Flexus Subwoofer"),
}
# Per-speaker versions: hostlink:<prefix><suffix> (string_; "" for an empty slot)
SPEAKER_VERSION_NODES = {
    "rx": "RxFirmwareVersion",
    "eq": "EqFirmwareVersion",
    "mcu": "McuFirmwareVersion",
    "hw": "HwVersion",
}
# Reads of a speaker's versions while its MCU / EQ still report nothing ("0.0.0"
# right after it links), one per poll, before waiting for the next change
SPEAKER_VERSION_READS = 3
# The soundbar's own component versions (read once per power-on, for diagnostics;
# hardware_revision also becomes the device's hw_version)
BAR_VERSION_PATHS = {
    "hardware_revision": "hostlink:hardwareRevision",
    "host_mcu": "hostlink:hostFirmwareVersion",
    "wireless_tx": "hostlink:txFirmwareVersion",
    "hdmi": "settings:/cinema/status/hdmiFwVersion",
    "release": "settings:/releasetext",
}
