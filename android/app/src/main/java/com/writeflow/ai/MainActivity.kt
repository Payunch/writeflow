package com.writeflow.ai

import android.content.Intent
import android.content.ActivityNotFoundException
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import android.view.inputmethod.InputMethodManager
import androidx.appcompat.app.AppCompatActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(32), dp(24), dp(24))
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }

        val title = TextView(this).apply {
            text = "WriteFlow AI (100% Free)"
            textSize = 22f
        }
        val emailInput = EditText(this).apply { hint = "Email" }
        val passInput = EditText(this).apply {
            hint = "Password (min 8 chars)"
            inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
        }
        val consentBox = CheckBox(this).apply {
            text = "Free Tier Notice: Anonymized text corrections may be used to improve our AI models."
        }
        val registerBtn = Button(this).apply { text = "Create Free Account" }
        val loginBtn = Button(this).apply { text = "Login" }
        val enableKeyboardBtn = Button(this).apply { text = "Enable WriteFlow Keyboard" }
        val selectKeyboardBtn = Button(this).apply { text = "Choose WriteFlow Keyboard" }
        val iconStudioBtn = Button(this).apply { text = "Open Icon Studio" }

        root.addView(title)
        root.addView(emailInput)
        root.addView(passInput)
        root.addView(consentBox)
        root.addView(registerBtn)
        root.addView(loginBtn)
        root.addView(enableKeyboardBtn)
        root.addView(selectKeyboardBtn)
        root.addView(iconStudioBtn)
        val scrollView = ScrollView(this).apply {
            isFillViewport = true
            addView(root)
        }
        setContentView(scrollView)

        iconStudioBtn.setOnClickListener {
            try {
                startActivity(
                    Intent(
                        Intent.ACTION_VIEW,
                        Uri.parse("https://writeflow.141.148.222.24.sslip.io/icon-studio.html")
                    )
                )
            } catch (_: ActivityNotFoundException) {
                Toast.makeText(this, "No browser is available to open Icon Studio.", Toast.LENGTH_SHORT).show()
            }
        }

        enableKeyboardBtn.setOnClickListener {
            startActivity(Intent(Settings.ACTION_INPUT_METHOD_SETTINGS))
        }

        selectKeyboardBtn.setOnClickListener {
            val inputMethodManager = getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager
            inputMethodManager.showInputMethodPicker()
        }

        registerBtn.setOnClickListener {
            if (!consentBox.isChecked) {
                Toast.makeText(this, "Please accept the free-tier notice.", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }
            CoroutineScope(Dispatchers.Main).launch {
                ApiClient.register(emailInput.text.toString().trim(), passInput.text.toString(), true)
                    .onSuccess { token ->
                        ApiClient.saveToken(this@MainActivity, token)
                        Toast.makeText(this@MainActivity, "Signed in! Highlight text in any app -> Fix with WriteFlow AI.", Toast.LENGTH_LONG).show()
                    }
                    .onFailure { Toast.makeText(this@MainActivity, it.message, Toast.LENGTH_SHORT).show() }
            }
        }

        loginBtn.setOnClickListener {
            CoroutineScope(Dispatchers.Main).launch {
                ApiClient.login(emailInput.text.toString().trim(), passInput.text.toString())
                    .onSuccess { token ->
                        ApiClient.saveToken(this@MainActivity, token)
                        Toast.makeText(this@MainActivity, "Logged in!", Toast.LENGTH_SHORT).show()
                    }
                    .onFailure { Toast.makeText(this@MainActivity, it.message, Toast.LENGTH_SHORT).show() }
            }
        }
    }

    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density).toInt()
}

