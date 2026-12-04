package com.controlcenter.agent

import android.content.Context
import androidx.work.Worker
import androidx.work.WorkerParameters
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

class HeartbeatWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        val prefs = applicationContext.getSharedPreferences("agent", Context.MODE_PRIVATE)
        val server = prefs.getString("server", null) ?: return Result.failure()
        val code = prefs.getString("code", null) ?: return Result.failure()
        var connection: HttpURLConnection? = null
        return try {
            val endpoint = URL("${server.trimEnd('/')}/agent/heartbeat")
            connection = (endpoint.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"; connectTimeout = 10000; readTimeout = 10000; doOutput = true
                setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
            }
            val body = "device_code=" + URLEncoder.encode(code, "UTF-8")
            connection.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            val status = connection.responseCode
            if (status in 200..299) Result.success() else if (status == 403) Result.failure() else Result.retry()
        } catch (_: Exception) { Result.retry() }
        finally { connection?.disconnect() }
    }
}
