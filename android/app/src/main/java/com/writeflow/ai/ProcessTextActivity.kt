package com.writeflow.ai

import android.app.Activity
import android.animation.ObjectAnimator
import android.animation.ValueAnimator
import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.animation.LinearInterpolator
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

/**
 * Handles Android's built-in ACTION_PROCESS_TEXT menu so users can highlight text
 * in any app and tap "Fix with WriteFlow AI" without needing AccessibilityService.
 */
class ProcessTextActivity : AppCompatActivity() {
    private var generationAnimator: ObjectAnimator? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val selectedText = intent.getCharSequenceExtra(Intent.EXTRA_PROCESS_TEXT)?.toString()
        val readOnly = intent.getBooleanExtra(Intent.EXTRA_PROCESS_TEXT_READONLY, false)
        val token = ApiClient.getToken(this)

        if (token.isNullOrBlank()) {
            Toast.makeText(this, "Please sign in to WriteFlow AI first.", Toast.LENGTH_SHORT).show()
            startActivity(Intent(this, MainActivity::class.java))
            finish()
            return
        }

        if (selectedText.isNullOrBlank() || readOnly) {
            finish()
            return
        }

        val progressView = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(24), dp(20), dp(24), dp(20))
        }
        val brandMark = TextView(this).apply {
            text = "W"
            textSize = 28f
            gravity = Gravity.CENTER
            setTextColor(Color.rgb(16, 185, 129))
            contentDescription = "WriteFlow is generating a suggestion"
        }
        val status = TextView(this).apply {
            text = "Improving text…"
            textSize = 14f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            setPadding(0, dp(12), 0, 0)
        }
        progressView.addView(brandMark, LinearLayout.LayoutParams(dp(72), dp(72)))
        progressView.addView(status)
        setContentView(progressView)
        generationAnimator = ObjectAnimator.ofFloat(brandMark, "rotation", 0f, 360f).apply {
            duration = 900
            repeatCount = ValueAnimator.INFINITE
            interpolator = LinearInterpolator()
            start()
        }

        CoroutineScope(Dispatchers.Main).launch {
            try {
                val result = ApiClient.checkText(token, selectedText, "fluent")
                result.onSuccess { (corrected, _) ->
                    val out = Intent().putExtra(Intent.EXTRA_PROCESS_TEXT, corrected)
                    setResult(Activity.RESULT_OK, out)
                }.onFailure { err ->
                    Toast.makeText(this@ProcessTextActivity, "Error: ${err.message}", Toast.LENGTH_SHORT).show()
                }
            } finally {
                generationAnimator?.cancel()
                generationAnimator = null
                finish()
            }
        }
    }

    override fun onDestroy() {
        generationAnimator?.cancel()
        generationAnimator = null
        super.onDestroy()
    }

    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density).toInt()
}

