package com.controlcenter.agent

import android.app.Activity
import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.content.res.ColorStateList
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors
import android.animation.ValueAnimator
import android.view.animation.LinearInterpolator
import java.util.concurrent.TimeUnit

class MainActivity : Activity() {
    private val prefs by lazy { getSharedPreferences("agent", MODE_PRIVATE) }
    private val executor = Executors.newSingleThreadExecutor()
    private lateinit var email: EditText
    private lateinit var password: EditText
    private lateinit var status: TextView
    private lateinit var submit: Button
    private lateinit var switch: Button
    private var registering = true
    private var bg = Color.rgb(16, 24, 39)
    private var surface = Color.rgb(27, 38, 56)
    private var primary = Color.rgb(85, 120, 246)
    private var foreground = Color.rgb(243, 246, 252)
    private var font = Typeface.create("sans-serif", Typeface.NORMAL)
    private var loadingAnimator: ValueAnimator? = null
    private val notificationRequestCode = 4107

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

        window.statusBarColor = bg
        window.navigationBarColor = bg
        window.decorView.setBackgroundColor(bg)

        val hasBackgroundImage = resources.getIdentifier("agent_background", "drawable", packageName) != 0
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(34), dp(24), dp(30))
            setBackgroundColor(if (hasBackgroundImage) Color.TRANSPARENT else bg)
        }
        val scroll = ScrollView(this).apply {
            isFillViewport = true
            setBackgroundColor(Color.TRANSPARENT)
            addView(content, ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
            ))
        }
        val root = FrameLayout(this).apply { setBackgroundColor(bg) }
        if (hasBackgroundImage) {
            val image = ImageView(this).apply {
                scaleType = ImageView.ScaleType.CENTER_CROP
                setImageResource(resources.getIdentifier("agent_background", "drawable", packageName))
            }
            root.addView(image, FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
            ))
            val shade = View(this).apply { setBackgroundColor(bg.withAlpha(105)) }
            root.addView(shade, FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
            ))
        }
        root.addView(scroll, FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
        ))

        val brand = TextView(this).apply {
            text = "RATNIK  /  SECURE DEVICE"
            textSize = 11f
            letterSpacing = 0.12f
            setTextColor(primary)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        val title = TextView(this).apply {
            text = getString(R.string.design_screen_title)
            textSize = 32f
            setTextColor(foreground)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        val subtitle = TextView(this).apply {
            text = getString(R.string.design_screen_description)
            textSize = 15f
            setTextColor(foreground.withAlpha(190))
            typeface = font
            setLineSpacing(dp(3).toFloat(), 1f)
        }
        content.addView(brand, matchWrap())
        content.addView(title, marginParams(top = 10))
        content.addView(subtitle, marginParams(top = 6, bottom = 24))

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(22), dp(20), dp(20))
            background = rounded(surface, 22)
        }
        val cardTitle = TextView(this).apply {
            text = "Учётная запись"
            textSize = 20f
            setTextColor(foreground)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        val cardHint = TextView(this).apply {
            text = "Войдите или создайте новую учебную запись"
            textSize = 13f
            setTextColor(foreground.withAlpha(175))
            typeface = font
        }
        card.addView(cardTitle, matchWrap())
        card.addView(cardHint, marginParams(top = 5, bottom = 20))

        email = EditText(this).apply {
            hint = "Email"
            setSingleLine(true)
            inputType = 33
            textSize = 15f
            setTextColor(foreground)
            setHintTextColor(foreground.withAlpha(145))
            typeface = font
            setPadding(dp(14), dp(13), dp(14), dp(13))
            background = rounded(bg, 12, foreground.withAlpha(45))
        }
        password = EditText(this).apply {
            hint = "Пароль · минимум 8 символов"
            setSingleLine(true)
            inputType = 129
            textSize = 15f
            setTextColor(foreground)
            setHintTextColor(foreground.withAlpha(145))
            typeface = font
            setPadding(dp(14), dp(13), dp(14), dp(13))
            background = rounded(bg, 12, foreground.withAlpha(45))
        }
        card.addView(fieldLabel("ЭЛЕКТРОННАЯ ПОЧТА"), marginParams(bottom = 7))
        card.addView(email, marginParams(bottom = 15))
        card.addView(fieldLabel("ПАРОЛЬ"), marginParams(bottom = 7))
        card.addView(password, matchWrap())

        submit = Button(this).apply {
            text = "Создать аккаунт"
            isAllCaps = false
            textSize = 15f
            minHeight = dp(52)
            setPadding(dp(16), dp(10), dp(16), dp(10))
            background = rounded(primary, 13)
            setTextColor(contrastColor(primary))
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        switch = Button(this).apply {
            text = "У меня уже есть аккаунт"
            isAllCaps = false
            textSize = 14f
            minHeight = dp(48)
            backgroundTintList = ColorStateList.valueOf(surface)
            setTextColor(foreground)
            typeface = font
        }
        card.addView(submit, marginParams(top = 20))
        card.addView(switch, marginParams(top = 8))
        content.addView(card, matchWrap())

        status = TextView(this).apply {
            text = "После входа устройство будет связано с вашей учётной записью."
            textSize = 13f
            setTextColor(foreground.withAlpha(180))
            typeface = font
            gravity = Gravity.CENTER
            setPadding(dp(12), dp(15), dp(12), dp(15))
        }
        content.addView(status, marginParams(top = 12))
        val footer = TextView(this).apply {
            text = "ЗАЩИЩЁННОЕ СОЕДИНЕНИЕ  ·  RATNIK"
            textSize = 10f
            letterSpacing = 0.08f
            setTextColor(foreground.withAlpha(110))
            gravity = Gravity.CENTER
            typeface = font
        }
        content.addView(footer, marginParams(top = 14))
        setContentView(root)

        submit.setOnClickListener { authenticate(if (registering) "register" else "login") }
        switch.setOnClickListener {
            registering = !registering
            submit.text = if (registering) "Создать аккаунт" else "Войти"
            switch.text = if (registering) "У меня уже есть аккаунт" else "Создать новый аккаунт"
            cardTitle.text = if (registering) "Создание аккаунта" else "Вход в аккаунт"
            cardHint.text = if (registering) "Укажите email и придумайте пароль" else "Введите данные существующей учётной записи"
            status.text = if (registering) "Новая учётная запись будет создана на защищённом сервере." else "Войдите, чтобы связать устройство с аккаунтом."
        }
        if (!prefs.getString("token", null).isNullOrBlank()) { showLoadingScreen(); startHeartbeat() }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun matchWrap() = LinearLayout.LayoutParams(
        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
    )

    private fun marginParams(top: Int = 0, bottom: Int = 0) =
        LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(top)
            bottomMargin = dp(bottom)
        }

    private fun rounded(color: Int, radiusDp: Int, strokeColor: Int? = null): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(radiusDp).toFloat()
            if (strokeColor != null) setStroke(dp(1), strokeColor)
        }

    private fun fieldLabel(value: String) = TextView(this).apply {
        text = value
        textSize = 10f
        letterSpacing = 0.08f
        setTextColor(foreground.withAlpha(175))
        typeface = Typeface.create(font, Typeface.BOLD)
    }

    private fun readColor(resource: Int, fallback: String): Int =
        try { Color.parseColor(getString(resource)) } catch (_: Exception) { Color.parseColor(fallback) }

    private fun Int.withAlpha(alpha: Int): Int =
        Color.argb(alpha, Color.red(this), Color.green(this), Color.blue(this))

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
        submit.isEnabled = false
        executor.execute {
            try {
                val payload = JSONObject().put("email", mail).put("password", pass)
                val result = postJson("https://android-control-center-v1.onrender.com/auth/$action", payload, null)
                val token = result.getString("token")
                prefs.edit().putString("token", token).putString("email", result.getString("email")).apply()
                runOnUiThread {
                    submit.isEnabled = true
                    showLoadingScreen()
                }
                startHeartbeat()
            } catch (e: Exception) {
                runOnUiThread {
                    submit.isEnabled = true
                    status.text = e.message ?: "Не удалось выполнить запрос"
                }
            }
        }
    }

    private fun startHeartbeat() {
        val heartbeat = OneTimeWorkRequestBuilder<HeartbeatWorker>().build()
        val periodic = PeriodicWorkRequestBuilder<HeartbeatWorker>(15, TimeUnit.MINUTES).build()
        WorkManager.getInstance(this).enqueue(heartbeat)
        WorkManager.getInstance(this).enqueueUniquePeriodicWork("device-heartbeat", ExistingPeriodicWorkPolicy.UPDATE, periodic)
    }

    private fun showLoadingScreen() {
        loadingAnimator?.cancel()
        val root = FrameLayout(this).apply { setBackgroundColor(bg) }
        val hasImage = resources.getIdentifier("agent_background", "drawable", packageName) != 0
        if (hasImage) {
            val image = ImageView(this).apply { scaleType = ImageView.ScaleType.CENTER_CROP; setImageResource(resources.getIdentifier("agent_background", "drawable", packageName)) }
            root.addView(image, FrameLayout.LayoutParams(-1, -1))
            root.addView(View(this).apply { setBackgroundColor(bg.withAlpha(125)) }, FrameLayout.LayoutParams(-1, -1))
        }
        val content = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; setPadding(dp(28), dp(28), dp(28), dp(28)) }
        val brand = TextView(this).apply { text = "RATNIK  /  SECURE DEVICE"; textSize = 11f; letterSpacing = 0.12f; gravity = Gravity.CENTER; setTextColor(primary); typeface = Typeface.create(font, Typeface.BOLD) }
        val title = TextView(this).apply { text = getString(R.string.design_screen_title); textSize = 30f; gravity = Gravity.CENTER; setTextColor(foreground); typeface = Typeface.create(font, Typeface.BOLD) }
        val description = TextView(this).apply { text = getString(R.string.design_screen_description); textSize = 14f; gravity = Gravity.CENTER; setTextColor(foreground.withAlpha(190)); typeface = font }
        val card = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; setPadding(dp(22), dp(24), dp(22), dp(22)); background = rounded(surface, 22) }
        val loadingTitle = TextView(this).apply { text = "Приложение загружается"; textSize = 17f; gravity = Gravity.CENTER; setTextColor(foreground); typeface = Typeface.create(font, Typeface.BOLD) }
        val loadingHint = TextView(this).apply { text = "Подготавливаем рабочее пространство…"; textSize = 13f; gravity = Gravity.CENTER; setTextColor(foreground.withAlpha(175)); typeface = font }
        val progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply { max = 100; progress = 0; progressTintList = ColorStateList.valueOf(primary); progressBackgroundTintList = ColorStateList.valueOf(foreground.withAlpha(35)) }
        card.addView(loadingTitle, matchWrap())
        card.addView(loadingHint, marginParams(top = 8, bottom = 20))
        card.addView(progress, LinearLayout.LayoutParams(-1, dp(7)))
        val connection = TextView(this).apply { text = "Устройство авторизовано · соединение установлено"; textSize = 11f; gravity = Gravity.CENTER; setTextColor(foreground.withAlpha(145)); typeface = font }
        val permissionsButton = Button(this).apply {
            text = "Настроить доступы устройства"
            isAllCaps = false
            setTextColor(contrastColor(primary))
            background = rounded(primary, 12)
            typeface = Typeface.create(font, Typeface.BOLD)
            setOnClickListener { showPermissionScreen() }
        }
        content.addView(brand, matchWrap())
        content.addView(title, marginParams(top = 14))
        content.addView(description, marginParams(top = 7, bottom = 28))
        content.addView(card, matchWrap())
        content.addView(connection, marginParams(top = 16))
        content.addView(permissionsButton, marginParams(top = 14))
        root.addView(content, FrameLayout.LayoutParams(-1, -1))
        setContentView(root)
        loadingAnimator = ValueAnimator.ofInt(0, 100).apply { duration = 2400L; repeatCount = ValueAnimator.INFINITE; repeatMode = ValueAnimator.RESTART; interpolator = LinearInterpolator(); addUpdateListener { progress.progress = it.animatedValue as Int }; start() }
    }

    private fun showPermissionScreen() {
        loadingAnimator?.cancel()
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(22), dp(28), dp(22), dp(24))
            setBackgroundColor(bg)
        }
        val scroll = ScrollView(this).apply { addView(root) }
        val title = TextView(this).apply {
            text = "Доступы устройства"
            textSize = 26f
            setTextColor(foreground)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        val intro = TextView(this).apply {
            text = "Выберите разрешения, которые действительно нужны. Android покажет системный запрос; вы можете отказаться или отозвать доступ позже в настройках телефона."
            textSize = 14f
            setTextColor(foreground.withAlpha(190))
            typeface = font
        }
        root.addView(title, marginParams(bottom = 8))
        root.addView(intro, marginParams(bottom = 20))
        val notificationGranted = Build.VERSION.SDK_INT < 33 ||
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        val notificationCard = permissionCard(
            "Уведомления",
            if (notificationGranted) "Разрешено" else "Не предоставлено",
            "Нужно для отображения служебных уведомлений приложения."
        )
        root.addView(notificationCard, marginParams(bottom = 12))
        val notificationButton = Button(this).apply {
            text = if (notificationGranted) "Уведомления разрешены" else "Разрешить уведомления"
            isAllCaps = false
            isEnabled = !notificationGranted && Build.VERSION.SDK_INT >= 33
            background = rounded(primary, 12)
            setTextColor(contrastColor(primary))
            setOnClickListener {
                if (Build.VERSION.SDK_INT >= 33) requestPermissions(
                    arrayOf(Manifest.permission.POST_NOTIFICATIONS), notificationRequestCode
                )
            }
        }
        root.addView(notificationButton, marginParams(bottom = 18))
        root.addView(permissionCard(
            "Трансляция экрана",
            "Требует отдельного подтверждения",
            "Android запрашивает системное подтверждение при каждом запуске сеанса захвата. Функция трансляции ещё не подключена."
        ), marginParams(bottom = 12))
        root.addView(permissionCard(
            "SMS",
            "Не подключено",
            "Доступ к SMS ограничен правилами Android и Google Play. Этот агент пока не запрашивает чтение или отправку сообщений."
        ), marginParams(bottom = 12))
        root.addView(permissionCard(
            "Удалённое управление",
            "Не подключено",
            "Управление экраном и действиями не активируется скрытно. Поддержка специальных возможностей требует отдельного включения пользователем на телефоне."
        ), marginParams(bottom = 20))
        val back = Button(this).apply {
            text = "Вернуться к экрану загрузки"
            isAllCaps = false
            backgroundTintList = ColorStateList.valueOf(surface)
            setTextColor(foreground)
            setOnClickListener { showLoadingScreen(); startHeartbeat() }
        }
        root.addView(back, matchWrap())
        setContentView(scroll)
    }

    private fun permissionCard(titleText: String, stateText: String, descriptionText: String) =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(15), dp(16), dp(15))
            background = rounded(surface, 14)
            addView(TextView(this@MainActivity).apply {
                text = titleText
                textSize = 16f
                setTextColor(foreground)
                typeface = Typeface.create(font, Typeface.BOLD)
            }, matchWrap())
            addView(TextView(this@MainActivity).apply {
                text = stateText
                textSize = 12f
                setTextColor(primary)
                typeface = Typeface.create(font, Typeface.BOLD)
            }, marginParams(top = 5))
            addView(TextView(this@MainActivity).apply {
                text = descriptionText
                textSize = 13f
                setTextColor(foreground.withAlpha(175))
                typeface = font
            }, marginParams(top = 7))
        }

    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>, grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == notificationRequestCode) {
            showPermissionScreen()
            startHeartbeat()
        }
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
        loadingAnimator?.cancel()
        executor.shutdown()
        super.onDestroy()
    }
}
