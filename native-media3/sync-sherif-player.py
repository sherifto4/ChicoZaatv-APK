from pathlib import Path
import re
import shutil

ROOT = Path("sherif-player-source/app/src/main")
TARGET = Path("android/app/src/main")
JAVA_SOURCE = ROOT / "java/com/sherifto/sherifplayer"
JAVA_TARGET = TARGET / "java/com/sherifto4/chicozaatv"
RES_SOURCE = ROOT / "res"
RES_TARGET = TARGET / "res"

if not (JAVA_SOURCE / "PlayerActivity.kt").is_file():
    raise SystemExit("Latest SHERIF_PLAYER PlayerActivity.kt was not found.")
if not (JAVA_SOURCE / "PlaybackService.kt").is_file():
    raise SystemExit("Latest SHERIF_PLAYER PlaybackService.kt was not found.")

JAVA_TARGET.mkdir(parents=True, exist_ok=True)
activity = (JAVA_SOURCE / "PlayerActivity.kt").read_text(encoding="utf-8")
activity = activity.replace("package com.sherifto.sherifplayer.player", "package com.sherifto4.chicozaatv", 1)
activity = activity.replace("com.sherifto.sherifplayer", "com.sherifto4.chicozaatv")
activity = activity.replace("class PlayerActivity :", "class ChicoZaaPlayerActivity :", 1)
if "class ChicoZaaPlayerActivity :" not in activity or "package com.sherifto4.chicozaatv" not in activity:
    raise SystemExit("Could not safely adapt the upstream SHERIF PLAYER Activity.")
(JAVA_TARGET / "ChicoZaaPlayerActivity.kt").write_text(activity, encoding="utf-8")

service = (JAVA_SOURCE / "PlaybackService.kt").read_text(encoding="utf-8")
service = service.replace("package com.sherifto.sherifplayer.player", "package com.sherifto4.chicozaatv", 1)
service = service.replace("com.sherifto.sherifplayer", "com.sherifto4.chicozaatv")
if "package com.sherifto4.chicozaatv" not in service:
    raise SystemExit("Could not safely adapt the upstream SHERIF PLAYER service.")
(JAVA_TARGET / "PlaybackService.kt").write_text(service, encoding="utf-8")

(RES_TARGET / "layout").mkdir(parents=True, exist_ok=True)
shutil.copy2(RES_SOURCE / "layout/activity_player.xml", RES_TARGET / "layout/activity_player.xml")
(RES_TARGET / "drawable").mkdir(parents=True, exist_ok=True)
# Copy the exact upstream player styles and every drawable used by the native
# player screen/service. Do not recreate or approximate the original layout.
(RES_TARGET / "values").mkdir(parents=True, exist_ok=True)
upstream_styles = (RES_SOURCE / "values/styles.xml").read_text(encoding="utf-8")
# AppTheme already belongs to Capacitor/ChicoZaa. Import only the original
# SHERIF PLAYER control styles to avoid a duplicate Android resource name.
app_theme_start = upstream_styles.find('<style name="AppTheme"')
if app_theme_start < 0:
    raise SystemExit("Could not find upstream AppTheme style.")
app_theme_end = upstream_styles.find("</style>", app_theme_start)
if app_theme_end < 0:
    raise SystemExit("Could not find the end of upstream AppTheme style.")
upstream_styles = (
    upstream_styles[:app_theme_start] +
    upstream_styles[app_theme_end + len("</style>"):]
)
(RES_TARGET / "values/sherif_player_styles.xml").write_text(
    upstream_styles,
    encoding="utf-8"
)

for name in (
    "bg_category_normal.xml",
    "bg_category_selected.xml",
    "bg_player_glass_control.xml",
    "bg_reference_tool_circle.xml",
    "ic_notification_close.xml",
):
    source = RES_SOURCE / "drawable" / name
    if not source.is_file():
        raise SystemExit(f"Missing upstream SHERIF PLAYER drawable: {source}")
    shutil.copy2(source, RES_TARGET / "drawable" / name)

required = (
    RES_TARGET / "layout" / "activity_player.xml",
    RES_TARGET / "values" / "sherif_player_styles.xml",
    RES_TARGET / "drawable" / "bg_category_normal.xml",
    RES_TARGET / "drawable" / "bg_category_selected.xml",
    RES_TARGET / "drawable" / "bg_player_glass_control.xml",
    RES_TARGET / "drawable" / "bg_reference_tool_circle.xml",
    RES_TARGET / "drawable" / "ic_notification_close.xml",
)
for resource in required:
    if not resource.is_file():
        raise SystemExit(f"SHERIF PLAYER integration is incomplete; missing {resource}")

print("Synced the exact SHERIF_PLAYER Activity, service, original layout, styles and required drawables.")
