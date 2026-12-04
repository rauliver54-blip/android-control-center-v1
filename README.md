# Android Control Center

Dockerized FastAPI admin panel for generating demonstration Android APKs and maintaining a device registry. Device control is not implemented; any future device agent must be explicitly installed and authorized by the device owner.

## Deploy
Use Docker with a persistent disk mounted at `/data`. Set `ADMIN_PASSWORD`, `SESSION_SECRET` (32+ random characters), `DATA_DIR=/data`, and `COOKIE_SECURE=true` behind HTTPS. Never commit secrets.

The APK builder currently produces a simple demonstration app. It does not provide release signing, a visual feature editor, OTA updates, or remote device control.