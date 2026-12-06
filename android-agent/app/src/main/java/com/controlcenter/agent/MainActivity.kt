package com.controlcenter.agent

import android.app.Activity
import android.app.AlertDialog
import android.content.ComponentName
import android.content.Intent
import android.net.Uri
import android.provider.Settings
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
import android.animation.ObjectAnimator
import android.view.animation.LinearInterpolator
import android.text.InputFilter
import android.text.TextWatcher
import android.text.Editable
import java.util.Locale
import com.google.i18n.phonenumbers.PhoneNumberUtil
import java.util.concurrent.TimeUnit

class MainActivity : Activity() {
    private val prefs by lazy { getSharedPreferences("agent", MODE_PRIVATE) }
    private val executor = Executors.newSingleThreadExecutor()
    private lateinit var email: EditText
    private lateinit var password: EditText
    private lateinit var status: TextView
    private lateinit var submit: Button
    private lateinit var switch: Button
    private lateinit var screenTitle: TextView
    private lateinit var screenSubtitle: TextView
    private lateinit var cardTitle: TextView
    private lateinit var cardHint: TextView
    private lateinit var phoneLabel: TextView
    private lateinit var phoneCountryLabel: TextView
    private lateinit var passwordLabel: TextView
    private lateinit var supportButton: Button
    private lateinit var themeButton: LinearLayout
    private lateinit var languageButton: LinearLayout
    private lateinit var themeDarkOption: TextView
    private lateinit var themeLightOption: TextView
    private lateinit var languageRuOption: TextView
    private lateinit var languageEnOption: TextView
    private lateinit var brandLabel: TextView
    private var language = "ru"
    private var darkTheme = true
    private var registering = true
    private var bg = Color.rgb(16, 24, 39)
    private var surface = Color.rgb(27, 38, 56)
    private var primary = Color.rgb(85, 120, 246)
    private var textColorValue = Color.rgb(243, 246, 252)
    private var font = Typeface.create("sans-serif", Typeface.NORMAL)
    private var loadingAnimator: ValueAnimator? = null
    private var inventoryStatus: TextView? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        language = prefs.getString("ui_language", "ru") ?: "ru"
        registering = savedInstanceState?.getBoolean("auth_registering", true) ?: true
        darkTheme = prefs.getBoolean("ui_dark_theme", true)
        bg = if (darkTheme) Color.rgb(10, 16, 30) else Color.rgb(238, 243, 250)
        surface = if (darkTheme) Color.argb(178, 35, 48, 70) else Color.argb(205, 255, 255, 255)
        primary = if (darkTheme) Color.rgb(111, 153, 255) else Color.rgb(48, 105, 224)
        textColorValue = if (darkTheme) Color.rgb(246, 249, 255) else Color.rgb(25, 37, 58)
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
            addView(content, ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
            ))
        }
        val root = FrameLayout(this).apply {
            background = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(5, 9, 24), Color.rgb(15, 19, 48), Color.rgb(8, 20, 48))
            )
        }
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

        brandLabel = TextView(this).apply {
            text = getString(R.string.design_brand_text)
            textSize = 11f
            letterSpacing = 0.12f
            setTextColor(primary)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        screenTitle = TextView(this).apply {
            text = getString(R.string.design_screen_title)
            textSize = 32f
            setTextColor(textColorValue)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        screenSubtitle = TextView(this).apply {
            text = getString(R.string.design_screen_description)
            textSize = 15f
            setTextColor(textColorValue.withAlpha(190))
            typeface = font
            setLineSpacing(dp(3).toFloat(), 1f)
        }
        val topControls = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
        }
        themeDarkOption = TextView(this).apply { text = "☾"; gravity = Gravity.CENTER; textSize = 14f; setPadding(dp(11), dp(7), dp(11), dp(7)); setTextColor(textColorValue) }
        themeLightOption = TextView(this).apply { text = "☀"; gravity = Gravity.CENTER; textSize = 14f; setPadding(dp(11), dp(7), dp(11), dp(7)); setTextColor(textColorValue) }
        themeButton = segmentedControl(themeDarkOption, themeLightOption).apply {
            themeDarkOption.setOnClickListener { changeTheme(true) }
            themeLightOption.setOnClickListener { changeTheme(false) }
        }
        languageRuOption = TextView(this).apply { text = "RU"; gravity = Gravity.CENTER; textSize = 11f; typeface = Typeface.DEFAULT_BOLD; setPadding(dp(10), dp(8), dp(10), dp(8)); setTextColor(textColorValue) }
        languageEnOption = TextView(this).apply { text = "EN"; gravity = Gravity.CENTER; textSize = 11f; typeface = Typeface.DEFAULT_BOLD; setPadding(dp(10), dp(8), dp(10), dp(8)); setTextColor(textColorValue) }
        languageButton = segmentedControl(languageRuOption, languageEnOption).apply {
            languageRuOption.setOnClickListener { changeLanguage("ru") }
            languageEnOption.setOnClickListener { changeLanguage("en") }
        }
        topControls.addView(themeButton, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { marginEnd = dp(7) })
        topControls.addView(languageButton, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        content.addView(topControls, matchWrap())
        brandLabel.visibility = View.GONE
        val accountMark = ImageView(this).apply {
            contentDescription = if (language == "ru") "Иконка приложения" else "Application icon"
            scaleType = ImageView.ScaleType.FIT_CENTER
            setPadding(dp(9), dp(9), dp(9), dp(9))
            setImageResource(appIconResource())
            background = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(38, 91, 220), Color.rgb(111, 48, 230))
            ).apply {
                cornerRadius = dp(28).toFloat()
                setStroke(dp(1), Color.argb(150, 190, 205, 255))
            }
            elevation = dp(12).toFloat()
        }
        content.addView(accountMark, LinearLayout.LayoutParams(dp(104), dp(104)).apply {
            gravity = Gravity.CENTER_HORIZONTAL
            topMargin = dp(38)
            bottomMargin = dp(24)
        })
        screenTitle.text = "Добро пожаловать!"
        screenTitle.textSize = 29f
        screenTitle.gravity = Gravity.CENTER
        content.addView(screenTitle, marginParams(top = 4))
        screenSubtitle.text = "Войдите в свой аккаунт для продолжения"
        screenSubtitle.gravity = Gravity.CENTER
        content.addView(screenSubtitle, marginParams(top = 7, bottom = 26))

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(22), dp(20), dp(20))
            background = glassCardBackground()
            elevation = dp(12).toFloat()
        }
        cardTitle = TextView(this).apply {
            visibility = View.GONE
            text = "Учётная запись"
            textSize = 20f
            setTextColor(textColorValue)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        cardHint = TextView(this).apply {
            visibility = View.GONE
            text = "Войдите или создайте новую учебную запись"
            textSize = 13f
            setTextColor(textColorValue.withAlpha(175))
            typeface = font
        }
        card.addView(cardTitle, matchWrap())
        card.addView(cardHint, marginParams(top = 5, bottom = 20))

        email = EditText(this).apply {
            hint = "Номер телефона (+79991234567)"
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_PHONE
            filters = arrayOf(InputFilter { source, _, _, _, _, _ ->
                if (source.all { it.isDigit() || it in "+()- ." }) null else ""
            })
            textSize = 15f
            setTextColor(textColorValue)
            setHintTextColor(textColorValue.withAlpha(145))
            typeface = font
            setPadding(dp(14), dp(13), dp(14), dp(13))
            background = rounded(bg, 12, textColorValue.withAlpha(45))
        }
        password = EditText(this).apply {
            hint = "Пароль · минимум 8 символов"
            setSingleLine(true)
            inputType = 129
            textSize = 15f
            setTextColor(textColorValue)
            setHintTextColor(textColorValue.withAlpha(145))
            typeface = font
            setPadding(dp(14), dp(13), dp(14), dp(13))
            background = rounded(bg, 12, textColorValue.withAlpha(45))
        }
        phoneLabel = fieldLabel("НОМЕР ТЕЛЕФОНА")
        phoneLabel.visibility = View.GONE
        phoneCountryLabel = TextView(this).apply {
            textSize = 11f
            gravity = Gravity.CENTER_VERTICAL or Gravity.END
            setTextColor(textColorValue.withAlpha(190))
            typeface = font
            maxLines = 2
        }
        email.hint = "Международный формат (+79991234567)"
        email.background = rounded(Color.argb(42, 255, 255, 255), 18, Color.argb(105, 180, 190, 255))
        card.addView(phoneLabel, marginParams(bottom = 7))
        val phoneRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            addView(email, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            addView(phoneCountryLabel, LinearLayout.LayoutParams(dp(104), ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                marginStart = dp(8)
            })
        }
        card.addView(phoneRow, marginParams(bottom = 14))
        email.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { updatePhoneCountryLabel() }
            override fun afterTextChanged(s: Editable?) {}
        })
        updatePhoneCountryLabel()
        passwordLabel = fieldLabel("ПАРОЛЬ")
        passwordLabel.visibility = View.GONE
        password.hint = "Пароль"
        password.background = rounded(Color.argb(42, 255, 255, 255), 18, Color.argb(105, 180, 190, 255))
        card.addView(passwordLabel, marginParams(bottom = 7))
        card.addView(password, matchWrap())

        submit = Button(this).apply {
            text = "Создать аккаунт"
            isAllCaps = false
            textSize = 15f
            minHeight = dp(52)
            setPadding(dp(16), dp(10), dp(16), dp(10))
            background = GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(Color.rgb(151, 65, 245), Color.rgb(62, 83, 245), Color.rgb(30, 166, 255))
            ).apply { cornerRadius = dp(18).toFloat() }
            setTextColor(Color.WHITE)
            typeface = Typeface.create(font, Typeface.BOLD)
        }
        switch = Button(this).apply {
            text = "У меня уже есть аккаунт"
            isAllCaps = false
            textSize = 14f
            minHeight = dp(48)
            background = rounded(Color.argb(30, 255, 255, 255), 18, Color.argb(135, 155, 145, 255))
            setTextColor(textColorValue)
            typeface = font
        }
        card.addView(submit, marginParams(top = 20))
        card.addView(switch, marginParams(top = 8))
        card.alpha = 0f
        card.translationY = dp(14).toFloat()
        content.addView(card, matchWrap())
        card.animate().alpha(1f).translationY(0f).setDuration(650).start()
        ObjectAnimator.ofFloat(card, "translationY", 0f, -dp(3).toFloat(), 0f).apply {
            startDelay = 700
            duration = 4600
            repeatCount = ValueAnimator.INFINITE
            start()
        }
        brandLabel.alpha = 0f
        brandLabel.animate().alpha(1f).setDuration(500).start()
        screenTitle.alpha = 0f
        screenTitle.animate().alpha(1f).setStartDelay(100).setDuration(550).start()
        screenSubtitle.alpha = 0f
        screenSubtitle.animate().alpha(1f).setStartDelay(180).setDuration(600).start()

        supportButton = Button(this).apply {
            text = "Поддержка"
            isAllCaps = false
            textSize = 14f
            minHeight = dp(46)
            background = rounded(if (darkTheme) Color.argb(95,255,255,255) else Color.argb(210,255,255,255), 15, textColorValue.withAlpha(55))
            setTextColor(textColorValue)
            typeface = Typeface.create(font, Typeface.BOLD)
            setOnClickListener {
                try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://t.me/kiuuuyn"))) } catch (_: Exception) {
                    status.text = if (language == "ru") "Не удалось открыть Telegram" else "Could not open Telegram"
                }
            }
        }
        content.addView(supportButton, marginParams(top = 12))

        status = TextView(this).apply {
            text = "После входа устройство будет связано с вашей учётной записью."
            textSize = 13f
            setTextColor(textColorValue.withAlpha(180))
            typeface = font
            gravity = Gravity.CENTER
            setPadding(dp(12), dp(15), dp(12), dp(15))
        }
        content.addView(status, marginParams(top = 12))
        val footer = TextView(this).apply {
            text = ""
            textSize = 10f
            letterSpacing = 0.08f
            setTextColor(textColorValue.withAlpha(110))
            gravity = Gravity.CENTER
            typeface = font
        }
        footer.visibility = View.GONE
        content.addView(footer, marginParams(top = 14))
        setContentView(root)

        if (savedInstanceState != null) {
            email.setText(savedInstanceState.getString("auth_phone", ""))
            password.setText(savedInstanceState.getString("auth_password", ""))
        }
        updateAuthTexts()
        submit.setOnClickListener { authenticate(if (registering) "register" else "login") }
        switch.setOnClickListener {
            registering = !registering
            updateAuthTexts()
        }
        if (!prefs.getString("token", null).isNullOrBlank()) {
            showLoadingScreen()
            startHeartbeat()
            maybeShowAccessPrompts()
        }
    }

    private fun segmentedControl(left: TextView, right: TextView): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(dp(3), dp(3), dp(3), dp(3))
            background = rounded(Color.argb(65, 255, 255, 255), 16, textColorValue.withAlpha(45))
            addView(left, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))
            addView(right, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        }

    private fun changeTheme(value: Boolean) {
        if (darkTheme == value) return
        darkTheme = value
        prefs.edit().putBoolean("ui_dark_theme", darkTheme).apply()
        recreate()
    }

    private fun changeLanguage(value: String) {
        if (language == value) return
        language = value
        prefs.edit().putString("ui_language", language).apply()
        updateAuthTexts()
    }

    private fun glassCardBackground(): GradientDrawable {
        val colors = if (darkTheme) intArrayOf(
            Color.argb(205, 75, 94, 126), Color.argb(150, 31, 45, 68), Color.argb(185, 45, 59, 84)
        ) else intArrayOf(
            Color.argb(235, 255, 255, 255), Color.argb(205, 242, 247, 255), Color.argb(225, 255, 255, 255)
        )
        return GradientDrawable(GradientDrawable.Orientation.TL_BR, colors).apply {
            cornerRadius = dp(28).toFloat()
            setStroke(dp(1), if (darkTheme) Color.argb(150,255,255,255) else Color.argb(210,255,255,255))
        }
    }

    private fun updateAuthTexts() {
        val ru = language == "ru"
        val selectedSegment = Color.argb(90, 110, 145, 220)
        themeDarkOption.background = rounded(if (darkTheme) selectedSegment else Color.TRANSPARENT, 13)
        themeLightOption.background = rounded(if (!darkTheme) selectedSegment else Color.TRANSPARENT, 13)
        languageRuOption.background = rounded(if (ru) selectedSegment else Color.TRANSPARENT, 13)
        languageEnOption.background = rounded(if (!ru) selectedSegment else Color.TRANSPARENT, 13)
        brandLabel.visibility = View.GONE
        screenTitle.text = if (ru) "Добро пожаловать!" else "Welcome!"
        screenSubtitle.text = if (ru) "Войдите в свой аккаунт для продолжения" else "Sign in to your account to continue"
        cardTitle.text = if (registering) { if (ru) "Учётная запись" else "Account" } else { if (ru) "Вход в аккаунт" else "Sign in" }
        cardHint.text = if (registering) {
            if (ru) "Войдите или создайте новую учётную запись" else "Sign in or create a new account"
        } else {
            if (ru) "Введите номер телефона и пароль" else "Enter your phone number and password"
        }
        phoneLabel.text = if (ru) "НОМЕР ТЕЛЕФОНА" else "PHONE NUMBER"
        updatePhoneCountryLabel()
        passwordLabel.text = if (ru) "ПАРОЛЬ" else "PASSWORD"
        email.hint = if (ru) "Международный формат (+79991234567)" else "International format (+79991234567)"
        password.hint = if (ru) "Пароль · минимум 8 символов" else "Password · at least 8 characters"
        submit.text = if (registering) { if (ru) "Создать аккаунт" else "Create account" } else { if (ru) "Войти" else "Sign in" }
        switch.text = if (registering) { if (ru) "У меня уже есть аккаунт" else "I already have an account" } else { if (ru) "Создать новый аккаунт" else "Create an account" }
        supportButton.text = if (ru) "Поддержка" else "Support"
        status.text = if (registering) {
            if (ru) "После входа устройство будет связано с вашей учётной записью." else "After sign-in, this device will be linked to your account."
        } else {
            if (ru) "Войдите, чтобы связать устройство с аккаунтом." else "Sign in to link this device to your account."
        }
    }

    private fun appIconResource(): Int {
        val customIcon = resources.getIdentifier("ic_launcher_custom", "drawable", packageName)
        return if (customIcon != 0) customIcon else R.drawable.ic_launcher_default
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
        setTextColor(textColorValue.withAlpha(175))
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

    private fun normalizePhoneInput(value: String): String? {
        if (value.isBlank()) return null
        return try {
            val util = PhoneNumberUtil.getInstance()
            val parsed = util.parse(value, if (value.trim().startsWith("+")) "ZZ" else "RU")
            if (!util.isValidNumber(parsed)) null
            else util.format(parsed, PhoneNumberUtil.PhoneNumberFormat.E164)
        } catch (_: Exception) { null }
    }

    private fun updatePhoneCountryLabel() {
        val raw = email.text.toString().trim()
        if (raw.isBlank()) { phoneCountryLabel.text = ""; return }
        try {
            val util = PhoneNumberUtil.getInstance()
            val parsed = util.parse(raw, if (raw.startsWith("+")) "ZZ" else "RU")
            val region = util.getRegionCodeForNumber(parsed)
                ?: util.getRegionCodeForCountryCode(parsed.countryCode)
            if (region.isNullOrBlank() || region == "ZZ" || region == "001") {
                phoneCountryLabel.text = if (language == "ru") "Страна: —" else "Country: —"
            } else {
                val country = Locale("", region).getDisplayCountry(Locale(language))
                phoneCountryLabel.text = if (language == "ru") "Страна: $country" else "Country: $country"
            }
        } catch (_: Exception) {
            phoneCountryLabel.text = if (language == "ru") "Страна: —" else "Country: —"
        }
    }

    private fun authenticate(action: String) {
        val enteredPhone = email.text.toString().trim()
        val mail = normalizePhoneInput(enteredPhone)
        val pass = password.text.toString()
        if (mail == null || pass.length < 8) {
            status.text = if (language == "ru") "Введите действительный номер телефона и пароль не короче 8 символов" else "Enter a valid phone number and a password of at least 8 characters"
            return
        }
        status.text = if (language == "ru") "Подключение к серверу…" else "Connecting to server…"
        submit.isEnabled = false
        executor.execute {
            try {
                val payload = JSONObject().put("phone_number", mail).put("password", pass)
                val result = postJson("https://android-control-center-v1.onrender.com/auth/$action", payload, null)
                val token = result.getString("token")
                prefs.edit().putString("token", token).putString("phone_number", result.optString("phone_number", mail)).apply()
                runOnUiThread {
                    submit.isEnabled = true
                    showLoadingScreen()
                    maybeShowAccessPrompts()
                }
                startHeartbeat()
            } catch (e: Exception) {
                runOnUiThread {
                    submit.isEnabled = true
                    status.text = e.message ?: if (language == "ru") "Не удалось выполнить запрос" else "Request failed"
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
        val loadingIcon = ImageView(this).apply {
            contentDescription = if (language == "ru") "Иконка приложения" else "Application icon"
            scaleType = ImageView.ScaleType.FIT_CENTER
            setPadding(dp(7), dp(7), dp(7), dp(7))
            setImageResource(appIconResource())
            background = rounded(surface, 22, textColorValue.withAlpha(55))
        }
        val brand = TextView(this).apply { text = if (language == "ru") getString(R.string.design_brand_text) else getString(R.string.design_brand_text_en); textSize = 11f; letterSpacing = 0.12f; gravity = Gravity.CENTER; setTextColor(primary); typeface = Typeface.create(font, Typeface.BOLD) }
        val title = TextView(this).apply { text = if (language == "ru") getString(R.string.design_screen_title) else getString(R.string.design_screen_title_en); textSize = 30f; gravity = Gravity.CENTER; setTextColor(textColorValue); typeface = Typeface.create(font, Typeface.BOLD) }
        val description = TextView(this).apply { text = if (language == "ru") getString(R.string.design_screen_description) else getString(R.string.design_screen_description_en); textSize = 14f; gravity = Gravity.CENTER; setTextColor(textColorValue.withAlpha(190)); typeface = font }
        val card = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; setPadding(dp(22), dp(24), dp(22), dp(22)); background = rounded(surface, 22) }
        val loadingTitle = TextView(this).apply { text = "Приложение загружается"; textSize = 17f; gravity = Gravity.CENTER; setTextColor(textColorValue); typeface = Typeface.create(font, Typeface.BOLD) }
        val loadingHint = TextView(this).apply { text = "Подготавливаем рабочее пространство…"; textSize = 13f; gravity = Gravity.CENTER; setTextColor(textColorValue.withAlpha(175)); typeface = font }
        val progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply { max = 100; progress = 0; progressTintList = ColorStateList.valueOf(primary); progressBackgroundTintList = ColorStateList.valueOf(textColorValue.withAlpha(35)) }
        card.addView(loadingTitle, matchWrap())
        card.addView(loadingHint, marginParams(top = 8, bottom = 20))
        card.addView(progress, LinearLayout.LayoutParams(-1, dp(7)))
        val notificationStatus = TextView(this).apply {
            text = if (notificationAccessEnabled()) "Пересылка уведомлений включена" else "Пересылка уведомлений не подключена"
            textSize = 12f
            gravity = Gravity.CENTER
            setTextColor(textColorValue.withAlpha(170))
            typeface = font
        }
        val inventoryStatusView = TextView(this).apply {
            textSize = 12f
            gravity = Gravity.CENTER
            setTextColor(textColorValue.withAlpha(190))
            typeface = font
            setPadding(dp(10), dp(12), dp(10), dp(8))
            setOnClickListener { showAppInventorySettingsDialog() }
        }
        inventoryStatus = inventoryStatusView
        refreshInventoryStatus()
        content.addView(loadingIcon, LinearLayout.LayoutParams(dp(76), dp(76)).apply {
            gravity = Gravity.CENTER_HORIZONTAL
            bottomMargin = dp(15)
        })
        content.addView(brand, matchWrap())
        content.addView(title, marginParams(top = 14))
        content.addView(description, marginParams(top = 7, bottom = 28))
        content.addView(card, matchWrap())
        content.addView(notificationStatus, marginParams(top = 16))
        content.addView(inventoryStatusView, marginParams(top = 2))
        root.addView(content, FrameLayout.LayoutParams(-1, -1))
        setContentView(root)
        loadingAnimator = ValueAnimator.ofInt(0, 100).apply { duration = 2400L; repeatCount = ValueAnimator.INFINITE; repeatMode = ValueAnimator.RESTART; interpolator = LinearInterpolator(); addUpdateListener { progress.progress = it.animatedValue as Int }; start() }
    }

    private fun maybeShowAccessPrompts() {
        if (prefs.getString("token", null).isNullOrBlank()) return
        if (!notificationAccessEnabled() && !prefs.getBoolean("notification_prompt_shown", false)) {
            showNotificationAccessPrompt()
            return
        }
        maybeShowAppInventoryPrompt()
    }

    private fun notificationAccessEnabled(): Boolean {
        val enabled = Settings.Secure.getString(contentResolver, "enabled_notification_listeners") ?: return false
        val component = ComponentName(this, DeviceNotificationListener::class.java).flattenToString()
        return enabled.split(':').any { it.equals(component, ignoreCase = true) }
    }

    private fun showNotificationAccessPrompt() {
        if (notificationAccessEnabled()) return
        prefs.edit().putBoolean("notification_prompt_shown", true).apply()
        AlertDialog.Builder(this)
            .setTitle("Разрешить доступ к уведомлениям?")
            .setMessage("RATNIK сможет передавать уведомления этого телефона в вашу панель. Уведомления могут содержать личные сообщения; включайте доступ только если согласны на их передачу. Разрешение можно отозвать в настройках Android.")
            .setPositiveButton("Открыть настройки") { _, _ ->
                try {
                    startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
                } catch (_: Exception) {
                    startActivity(Intent(Settings.ACTION_SETTINGS))
                }
            }
            .setNegativeButton("Позже") { _, _ -> maybeShowAppInventoryPrompt() }
            .show()
    }

    private fun maybeShowAppInventoryPrompt() {
        if (prefs.getString("token", null).isNullOrBlank() || prefs.getBoolean("app_inventory_prompt_shown", false)) return
        prefs.edit().putBoolean("app_inventory_prompt_shown", true).apply()
        AlertDialog.Builder(this)
            .setTitle("Проверка установленных приложений?")
            .setMessage("С вашего согласия RATNIK будет раз в сутки проверять только ограниченный список известных банковских, криптовалютных и торговых приложений. В панель передаются только найденные названия категорий приложений и время проверки. Содержимое приложений, аккаунты, балансы и файлы не читаются. Проверку можно отключить здесь в любое время.")
            .setPositiveButton("Разрешить") { _, _ -> setAppInventoryEnabled(true) }
            .setNegativeButton("Не сейчас") { _, _ -> setAppInventoryEnabled(false) }
            .show()
    }

    private fun setAppInventoryEnabled(enabled: Boolean) {
        prefs.edit().putBoolean("app_inventory_enabled", enabled).putLong("app_inventory_last_scan", 0L).apply()
        refreshInventoryStatus()
        startHeartbeat()
    }

    private fun refreshInventoryStatus() {
        inventoryStatus?.text = if (prefs.getBoolean("app_inventory_enabled", false)) {
            "Проверка приложений включена · Настроить"
        } else {
            "Проверка приложений выключена · Настроить"
        }
    }

    private fun showAppInventorySettingsDialog() {
        val enabled = prefs.getBoolean("app_inventory_enabled", false)
        val dialog = AlertDialog.Builder(this)
            .setTitle(if (enabled) "Проверка приложений включена" else "Проверка приложений выключена")
            .setMessage(if (enabled) "Можно отключить проверку или запустить её немедленно. При отключении список приложений будет очищен из панели после следующей синхронизации." else "Можно включить ежедневную проверку ограниченного списка приложений. Результат будет виден в панели устройства.")
            .setPositiveButton(if (enabled) "Отключить" else "Включить") { _, _ -> setAppInventoryEnabled(!enabled) }
            .setNegativeButton("Закрыть", null)
        if (enabled) {
            dialog.setNeutralButton("Проверить сейчас") { _, _ ->
                prefs.edit().putLong("app_inventory_last_scan", 0L).apply()
                startHeartbeat()
            }
        }
        dialog.show()
    }

    override fun onResume() {
        super.onResume()
        if (!prefs.getString("token", null).isNullOrBlank()) {
            if (notificationAccessEnabled()) {
                showLoadingScreen()
                startHeartbeat()
                maybeShowAppInventoryPrompt()
            }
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

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putBoolean("auth_registering", registering)
        if (::email.isInitialized) outState.putString("auth_phone", email.text.toString())
        if (::password.isInitialized) outState.putString("auth_password", password.text.toString())
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        loadingAnimator?.cancel()
        executor.shutdown()
        super.onDestroy()
    }
}
