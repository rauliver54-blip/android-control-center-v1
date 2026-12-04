package com.controlcenter.agent

import android.app.Activity
import android.net.Uri
import android.os.Bundle
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class MainActivity : Activity() {
    private val prefs by lazy { getSharedPreferences("agent", MODE_PRIVATE) }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(32, 40, 32, 32) }
        val title = TextView(this).apply { text = getString(R.string.app_name); textSize = 24f }
        val note = TextView(this).apply { text = "Агент отправляет только сигнал присутствия. Удалённые команды и сбор личных данных не поддерживаются."; textSize = 14f }
        val server = EditText(this).apply { hint = "Адрес панели"; setSingleLine(true); setText(prefs.getString("server", "https://android-control-center-v1.onrender.com")) }
        val code = EditText(this).apply { hint = "Код привязки из панели"; setSingleLine(true); setText(prefs.getString("code", "")) }
        val button = Button(this).apply { text = "Подключить устройство" }
        layout.addView(title); layout.addView(note)
        layout.addView(server, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        layout.addView(code, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        layout.addView(button)
        setContentView(layout)
        button.setOnClickListener {
            val base = server.text.toString().trim().trimEnd('/')
            val pairing = code.text.toString().trim()
            val parsed = Uri.parse(base)
            if (parsed.scheme != "https" || parsed.host != "android-control-center-v1.onrender.com" || parsed.port != -1 || pairing.isBlank()) {
                Toast.makeText(this, "Укажите официальный HTTPS-адрес панели и код привязки", Toast.LENGTH_LONG).show(); return@setOnClickListener
            }
            prefs.edit().putString("server", base).putString("code", pairing).apply()
            val immediate = OneTimeWorkRequestBuilder<HeartbeatWorker>().build()
            val periodic = PeriodicWorkRequestBuilder<HeartbeatWorker>(15, TimeUnit.MINUTES).build()
            WorkManager.getInstance(this).enqueue(immediate)
            WorkManager.getInstance(this).enqueueUniquePeriodicWork("device-heartbeat", ExistingPeriodicWorkPolicy.UPDATE, periodic)
            Toast.makeText(this, "Настройки сохранены. Первый сигнал отправляется.", Toast.LENGTH_LONG).show()
        }
    }
}
