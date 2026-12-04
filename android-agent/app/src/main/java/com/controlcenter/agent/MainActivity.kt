package com.controlcenter.agent

import android.app.Activity
import android.os.Bundle
import android.graphics.Color
import android.graphics.Typeface
import android.content.res.ColorStateList
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class MainActivity : Activity() {
    private val prefs by lazy { getSharedPreferences("agent", MODE_PRIVATE) }
    private val executor = Executors.newSingleThreadExecutor()
    private lateinit var email: EditText
    private lateinit var password: EditText
    private lateinit var status: TextView
    private var registering = true
    private var bg = Color.rgb(16, 24, 39)
    private var surface = Color.rgb(27, 38, 56)
    private var primary = Color.rgb(85, 120, 246)
    private var foreground = Color.rgb(243, 246, 252)
    private var font = Typeface.create("sans-serif", Typeface.NORMAL)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        bg = readColor(R.string.design_background, "#101827")
        surface = readColor(R.string.design_surface, "#1B2638")
        primary = readColor(R.string.design_primary, "#5578F6")
        foreground = readColor(R.string.design_text, "#F3F6FC")
        font = when (getString(R.string.design_font)) {
            "serif" -> Typeface.create("serif", Typeface.NORMAL)
            "monospace" -> Typeface.create("monospace", Typeface.NORMAL)
            else -> Typeface.create("sans-serif", Typeface.NORMAL)
        }

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32, 48, 32, 32)
            setBackgroundColor(bg)
        }
        val title = TextView(this).apply {
            text = "Ратник"
            textSize = 28f
            setTextColor(foreground)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        val subtitle = TextView(this).apply {
            text = "Войдите или создайте учебную учётную запись"
            textSize = 15f
            setTextColor(foreground)
            typeface = font
        }
        email = EditText(this).apply {
            hint = "Email"
            setSingleLine(true)
            inputType = 33
            setTextColor(foreground)
            setHintTextColor(foreground.withAlpha(150))
            typeface = font
        }
        password = EditText(this).apply {
            hint = "Пароль (не менее 8 символов)"
            setSingleLine(true)
            inputType = 129
            setTextColor(foreground)
            setHintTextColor(foreground.withAlpha(150))
            typeface = font
        }
        val submit = Button(this).apply {
            text = "Создать аккаунт"
            backgroundTintList = ColorStateList.valueOf(primary)
            setTextColor(contrastColor(primary))
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        val switch = Button(this).apply {
            text = "У меня уже есть аккаунт"
            backgroundTintList = ColorStateList.valueOf(surface)
            setTextColor(foreground)
            typeface = font
        }
        status = TextView(this).apply {
            text = "Устройство подключается только к вашему аккаунту. Агент отправляет сигнал присутствия."
            textSize = 14f
            setTextColor(foreground)
            typeface = font
        }
        layout.addView(title)
        layout.addView(subtitle)
        layout.addView(email, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        layout.addView(password, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        layout.addView(submit)
        layout.addView(switch)
        layout.addView(status)
        setContentView(layout)

        submit.setOnClickListener { authenticate(if (registering) "register" else "login") }
        switch.setOnClickListener {
            registering = !registering
            submit.text = if (registering) "Создать аккаунт" else "Войти"
            switch.text = if (registering) "У меня уже есть аккаунт" else "Создать новый аккаунт"
            status.text = if (registering) "Регистрация нового учебного аккаунта" else "Вход в существующий аккаунт"
        }
        if (!prefs.getString("token", null).isNullOrBlank()) showConnected()
    }

    private fun readColor(resource: Int, fallback: String): Int =
        try { Color.parseColor(getString(resource)) } catch (_: Exception) { Color.parseColor(fallback) }

    private fun Int.withAlpha(alpha: Int): Int = Color.argb(alpha, Color.red(this), Color.green(this), Color.blue(this))

    private fun contrastColor(color: Int): Int {
        val luminance = (0.299 * Color.red(color) + 0.587 * Color.green(color) + 0.114 * Color.blue(color))
        return if (luminance > 150) Color.BLACK else Color.WHITE
    }

    private fun authenticate(action: String) {
        val mail = email.text.toString().trim()
        val pass = password.text.toString()
        if (mail.isBlank() || pass.length < 8) {
            status.text = "Проверьте email и пароль: минимум 8 символов"
            return
        }
        status.text = "Подключение к серверу…"
        executor.execute {
            try {
                val payload = JSONObject().put("email", mail).put("password", pass)
                val result = postJson("https://android-control-center-v1.onrender.com/auth/$action", payload, null)
                val token = result.getString("token")
                prefs.edit().putString("token", token).putString("email", result.getString("email")).apply()
                runOnUiThread { showConnected() }
                val heartbeat = OneTimeWorkRequestBuilder<HeartbeatWorker>().build()
                val periodic = PeriodicWorkRequestBuilder<HeartbeatWorker>(15, TimeUnit.MINUTES).build()
                WorkManager.getInstance(this).enqueue(heartbeat)
                WorkManager.getInstance(this).enqueueUniquePeriodicWork(
                    "device-heartbeat", ExistingPeriodicWorkPolicy.UPDATE, periodic
                )
            } catch (e: Exception) {
                runOnUiThread { status.text = e.message ?: "Не удалось выполнить запрос" }
            }
        }
    }

    private fun showConnected() {
        status.text = "Выполнен вход: ${prefs.getString("email", "")}\nУстройство связано с аккаунтом."
    }

    private fun postJson(url: String, payload: JSONObject, token: String?): JSONObject {
        val connection = (URL(url).openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = 15000
            readTimeout = 15000
            doOutput = true
            setRequestProperty("Content-Type", "application/json; charset=utf-8")
            if (!token.isNullOrBlank()) setRequestProperty("Authorization", "Bearer $token")
        }
        return try {
            connection.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: "{}"
            val json = JSONObject(text)
            if (code !in 200..299) throw IllegalStateException(json.optString("detail", "Ошибка сервера: $code"))
            json
        } finally {
            connection.disconnect()
        }
    }

    override fun onDestroy() {
        executor.shutdown()
        super.onDestroy()
    }
}
