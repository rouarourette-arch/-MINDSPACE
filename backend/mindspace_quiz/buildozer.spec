[app]
title = MINDSPACE Quiz
package.name = mindspacequiz
package.domain = org.mindspace

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
source.exclude_dirs = tests, bin, .buildozer, __pycache__

version = 1.0.0

# kivy is the only dependency; everything else is the Python standard library.
requirements = python3,kivy==2.3.0

orientation = portrait
fullscreen = 0

android.archs = arm64-v8a, armeabi-v7a
android.api = 34
android.minapi = 24
android.accept_sdk_license = True
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
