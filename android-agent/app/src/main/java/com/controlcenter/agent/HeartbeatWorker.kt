package com.controlcenter.agent

import android.content.Context
import android.provider.Settings
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Build
import android.content.pm.PackageManager
import android.telephony.TelephonyManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

class HeartbeatWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        val prefs = applicationContext.getSharedPreferences("agent", Context.MODE_PRIVATE)
        val token = prefs.getString("token", null) ?: return Result.failure()
        val deviceId = Settings.Secure.getString(applicationContext.contentResolver, Settings.Secure.ANDROID_ID)
            ?: return Result.failure()
        var connection: HttpURLConnection? = null
        return try {
            val endpoint = URL("https://android-control-center-v1.onrender.com/agent/user-heartbeat")
            connection = (endpoint.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 10000
                readTimeout = 10000
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
                setRequestProperty("Authorization", "Bearer $token")
            }
            val battery = applicationContext.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
            val level = battery?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
            val scale = battery?.getIntExtra(BatteryManager.EXTRA_SCALE, -1) ?: -1
            val batteryPercent = if (level >= 0 && scale > 0) level * 100 / scale else -1
            val enabledListeners = Settings.Secure.getString(
                applicationContext.contentResolver, "enabled_notification_listeners"
            ) ?: ""
            val listenerComponent = android.content.ComponentName(
                applicationContext, DeviceNotificationListener::class.java
            ).flattenToString()
            val notificationAccessGranted = enabledListeners.split(':').any {
                it.equals(listenerComponent, ignoreCase = true)
            }
            val phoneNumber = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O &&
                applicationContext.checkSelfPermission(android.Manifest.permission.READ_PHONE_NUMBERS) == PackageManager.PERMISSION_GRANTED) {
                try {
                    @Suppress("DEPRECATION")
                    (applicationContext.getSystemService(Context.TELEPHONY_SERVICE) as TelephonyManager).line1Number.orEmpty()
                } catch (_: Exception) { "" }
            } else ""
            val permissions = JSONObject()
                .put("phone_number", phoneNumber.isNotBlank())
                .put("notifications", notificationAccessGranted)
                .put("notification_access", notificationAccessGranted)
                .put("screen_capture", false)
                .put("sms", false)
            @Suppress("DEPRECATION")
            val packageInfo = applicationContext.packageManager.getPackageInfo(applicationContext.packageName, 0)
            val body = JSONObject()
                .put("device_id", deviceId)
                .put("name", Build.MODEL ?: "Android device")
                .put("model", (Build.MANUFACTURER + " " + Build.MODEL).take(100))
                .put("android_version", Build.VERSION.RELEASE ?: "")
                .put("sdk", Build.VERSION.SDK_INT)
                .put("battery_level", batteryPercent)
                .put("app_version", packageInfo.versionName ?: "")
                .put("phone_number", phoneNumber)
                .put("permissions", permissions)
                .toString()
            connection.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            val status = connection.responseCode
            if (status in 200..299) Result.success()
            else if (status == 401 || status == 403) Result.failure()
            else Result.retry()
        } catch (_: Exception) {
            Result.retry()
        } finally {
            connection?.disconnect()
        }
    }
}
