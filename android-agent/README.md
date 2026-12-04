# Control Center Agent (heartbeat prototype)

This Android app is an explicitly installed, owner-configured companion. It asks for only Internet access and sends a small heartbeat containing the pairing code to `/agent/heartbeat`. It does not request Accessibility, contacts, SMS, location, microphone, camera, or screen-capture permissions. It does not receive or execute remote commands.

Build with Android Studio or Gradle 8.9 + JDK 17. Install the debug APK, enter the HTTPS control-center URL and the pairing code shown beside the device record in the admin panel, then tap **Connect device**. WorkManager schedules periodic heartbeats (Android may defer them to preserve battery).

Revoking the device in the admin panel invalidates its pairing code; subsequent heartbeat requests are rejected.
