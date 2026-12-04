package com.controlcenter.agent

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.app.Notification
import android.provider.Settings
import android.content.pm.PackageManager
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.concurrent.Executors

/**
 * Runs only after the device owner explicitly enables RATNIK in Android's
 * Notification access settings. Notification text is OTP-redacted before upload.
 */
class DeviceNotificationListener : NotificationListenerService() {
    private val io = Executors.newSingleThreadExecutor()

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        if (sbn.packageName == packageName) return
        val n = sbn.notification ?: return
        if ((n.flags and Notification.FLAG_ONGOING_EVENT) != 0) return
        if ((n.flags and Notification.FLAG_GROUP_SUMMARY) != 0) return

        val extras = n.extras ?: return
        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()?.trim().orEmpty()
        val text = (
            extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
                ?: extras.getCharSequence(Notification.EXTRA_TEXT)
                ?: extras.getCharSequence(Notification.EXTRA_SUB_TEXT)
            )?.toString()?.trim().orEmpty()
        if (title.isBlank() && text.isBlank()) return

        val sensitiveContext = Regex("(?i)(код|code|otp|парол|password|verification|подтвержден)")
            .containsMatchIn("$title $text")
        val safeTitle = redactSensitiveCodes(title, sensitiveContext).take(300)
        val safeText = redactSensitiveCodes(text, sensitiveContext).take(1200)
        val appName = try {
            val info = packageManager.getApplicationInfo(sbn.packageName, 0)
            packageManager.getApplicationLabel(info).toString().take(100)
        } catch (_: PackageManager.NameNotFoundException) {
            sbn.packageName.take(120)
        }
        val isoTime = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US).apply {
            timeZone = TimeZone.getTimeZone("UTC")
        }.format(Date(sbn.postTime))
        val payload = JSONObject()
            .put("device_id", Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID) ?: "")
            .put("package_name", sbn.packageName.take(180))
            .put("app_name", appName)
            .put("title", safeTitle)
            .put("text", safeText)
            .put("posted_at", isoTime)

        io.execute { sendNotification(payload) }
    }

    private fun redactSensitiveCodes(value: String, force: Boolean): String {
        if (!force) return value
        return Regex("\\b\\d{4,8}\\b").replace(value, "[код скрыт]")
    }

    private fun sendNotification(payload: JSONObject) {
        val prefs = getSharedPreferences("agent", MODE_PRIVATE)
        val token = prefs.getString("token", null) ?: return
        val deviceId = payload.optString("device_id")
        if (deviceId.isBlank()) return
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("https://android-control-center-v1.onrender.com/agent/notifications")
                .openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 10000
                readTimeout = 10000
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
                setRequestProperty("Authorization", "Bearer $token")
            }
            connection.outputStream.use {
                it.write(payload.toString().toByteArray(Charsets.UTF_8))
            }
            connection.responseCode
        } catch (_: Exception) {
            // NotificationListenerService will continue receiving later notifications.
        } finally {
            connection?.disconnect()
        }
    }

    override fun onDestroy() {
        io.shutdown()
        super.onDestroy()
    }
}
