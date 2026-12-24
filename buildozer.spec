[app]
title = FF Assist
package.name = ffassist
package.domain = org.venice
source.dir = .
source.include_exts = py,png,jpg,kv,xml
version = 1.0
requirements = python3,kivy,numpy,pyjnius
orientation = landscape
fullscreen = 1
android.api = 34
android.minapi = 30
android.ndk_api = 30
android.archs = arm64-v8a, armeabi-v7a
android.permissions = FOREGROUND_SERVICE, FOREGROUND_SERVICE_MEDIA_PROJECTION, POST_NOTIFICATIONS
android.add_src = java_src
android.add_resources = res/xml:res/xml
android.extra_manifest_application_arguments = <service android:name="org.venice.ffassist.AssistService" android:exported="false" android:foregroundServiceType="mediaProjection" /><service android:name="org.venice.ffassist.TouchService" android:exported="true" android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"><intent-filter><action android:name="android.accessibilityservice.AccessibilityService"/></intent-filter><meta-data android:name="android.accessibilityservice" android:resource="@xml/accessibility_config"/></service><activity android:name="org.venice.ffassist.PermActivity" android:exported="false" android:theme="@android:style/Theme.Translucent.NoTitleBar" />

[buildozer]
log_level = 2
warn_on_root = 1