from pathlib import Path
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
activity = activity.replace("import com.sherifto.sherifplayer.R", "import com.sherifto4.chicozaatv.R")
activity = activity.replace("class PlayerActivity :", "class ChicoZaaPlayerActivity :", 1)
if "class ChicoZaaPlayerActivity :" not in activity or "package com.sherifto4.chicozaatv" not in activity:
    raise SystemExit("Could not safely adapt the upstream SHERIF PLAYER Activity.")
(JAVA_TARGET / "ChicoZaaPlayerActivity.kt").write_text(activity, encoding="utf-8")

service = (JAVA_SOURCE / "PlaybackService.kt").read_text(encoding="utf-8")
service = service.replace("package com.sherifto.sherifplayer.player", "package com.sherifto4.chicozaatv", 1)
service = service.replace("import com.sherifto.sherifplayer.R", "import com.sherifto4.chicozaatv.R")
if "package com.sherifto4.chicozaatv" not in service:
    raise SystemExit("Could not safely adapt the upstream SHERIF PLAYER service.")
(JAVA_TARGET / "PlaybackService.kt").write_text(service, encoding="utf-8")

(RES_TARGET / "layout").mkdir(parents=True, exist_ok=True)
shutil.copy2(RES_SOURCE / "layout/activity_player.xml", RES_TARGET / "layout/activity_player.xml")
(RES_TARGET / "drawable").mkdir(parents=True, exist_ok=True)
for name in ("bg_category_normal.xml", "bg_category_selected.xml"):
    shutil.copy2(RES_SOURCE / "drawable" / name, RES_TARGET / "drawable" / name)

print("Synced current SHERIF_PLAYER/main native player code and layout into ChicoZaa.")
