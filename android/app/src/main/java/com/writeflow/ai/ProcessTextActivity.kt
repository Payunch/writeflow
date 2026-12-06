package com.writeflow.ai

import android.app.Activity
import android.content.Intent
import android.os.Bundle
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

        CoroutineScope(Dispatchers.Main).launch {
            val result = ApiClient.checkText(token, selectedText, "fluent")
            result.onSuccess { (corrected, _) ->
                val out = Intent().putExtra(Intent.EXTRA_PROCESS_TEXT, corrected)
                setResult(Activity.RESULT_OK, out)
            }.onFailure { err ->
                Toast.makeText(this@ProcessTextActivity, "Error: ${err.message}", Toast.LENGTH_SHORT).show()
            }
            finish()
        }
    }
}

