# Android Control Center

Dockerized FastAPI admin panel for generating demonstration Android APKs and maintaining a device registry. Device control is not implemented; any future device agent must be explicitly installed and authorized by the device owner.

## Deploy
Use Docker with a persistent disk mounted at `/data`. Set `ADMIN_PASSWORD`, `SESSION_SECRET` (32+ random characters), `DATA_DIR=/data`, and `COOKIE_SECURE=true` behind HTTPS. Never commit secrets.

The APK builder currently produces a simple demonstration app. It does not provide release signing, a visual feature editor, OTA updates, or remote device control.

## Device-agent handshake (foundation only)

The admin dashboard issues a random pairing code for each device record. An explicitly installed and owner-authorized Android agent can POST `device_code` as form data to `/agent/heartbeat`. A valid code updates the device state and last-seen timestamp. Revoking a device rotates its code, invalidating the previous credential. This endpoint is only an authenticated heartbeat; it does not yet execute remote commands, collect device contents, or provide screen/control access. A minimal heartbeat-only Android agent source project is included under `android-agent/`; the admin dashboard exposes a **Build Agent APK** action. The agent asks the owner to enter the pairing code and sends a heartbeat every 15 minutes (subject to Android scheduling). It does not provide remote control.

## Project management

Projects can be created, edited, built as debug APKs, and deleted from the admin dashboard. APK builds require the Android SDK Docker image. The current Render Free service has ephemeral storage; project/device records and generated APKs are not guaranteed to survive service replacement or restart until a persistent data volume or external database/storage is configured.
