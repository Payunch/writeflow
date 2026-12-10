package com.writeflow.ai

import android.content.Intent
import android.graphics.Color
import android.inputmethodservice.InputMethodService
import android.animation.ObjectAnimator
import android.animation.ValueAnimator
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.view.animation.LinearInterpolator
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class WriteFlowKeyboardService : InputMethodService() {
    private lateinit var statusView: TextView
    private lateinit var generationMark: TextView
    private lateinit var improveButton: Button
    private lateinit var applyButton: Button
    private lateinit var dismissButton: Button
    private var passwordField = false
    private var shifted = false
    private var inputGeneration = 0
    private var pendingCorrection: PendingCorrection? = null
    private var generationAnimator: ObjectAnimator? = null

    override fun onCreateInputView(): View {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(4), dp(4), dp(4), dp(4))
            setBackgroundColor(Color.rgb(27, 31, 39))
        }

        val toolbar = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            orientation = LinearLayout.HORIZONTAL
        }
        improveButton = Button(this).apply {
            text = "Improve"
            isAllCaps = false
            setOnClickListener { improveText() }
        }
        generationMark = TextView(this).apply {
            text = "W"
            gravity = Gravity.CENTER
            textSize = 16f
            setTextColor(Color.rgb(16, 185, 129))
            contentDescription = "WriteFlow is generating a suggestion"
            visibility = View.GONE
        }
        applyButton = Button(this).apply {
            text = "Apply"
            isAllCaps = false
            visibility = View.GONE
            setOnClickListener { applyCorrection() }
        }
        dismissButton = Button(this).apply {
            text = "Dismiss"
            isAllCaps = false
            visibility = View.GONE
            setOnClickListener { clearPendingCorrection("Suggestion dismissed") }
        }
        statusView = TextView(this).apply {
            text = "WriteFlow suggestions are manual"
            setTextColor(Color.WHITE)
            textSize = 12f
            setPadding(dp(8), 0, dp(4), 0)
        }
        toolbar.addView(improveButton)
        toolbar.addView(generationMark, LinearLayout.LayoutParams(dp(32), dp(48)))
        toolbar.addView(statusView, LinearLayout.LayoutParams(0, dp(48), 1f))
        toolbar.addView(applyButton)
        toolbar.addView(dismissButton)
        root.addView(toolbar)

        addRow(root, listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", "0")) { commit(it) }
        addRow(root, listOf("q", "w", "e", "r", "t", "y", "u", "i", "o", "p")) { commit(it) }
        addRow(root, listOf("a", "s", "d", "f", "g", "h", "j", "k", "l")) { commit(it) }

        val bottomLetters = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        addActionKey(bottomLetters, "Shift") {
            shifted = !shifted
            statusView.text = if (shifted) "Shift on" else "WriteFlow suggestions are manual"
        }
        listOf("z", "x", "c", "v", "b", "n", "m").forEach { key ->
            addKey(bottomLetters, key) { commit(it) }
        }
        addActionKey(bottomLetters, "Del") {
            currentInputConnection?.deleteSurroundingTextInCodePoints(1, 0)
        }
        root.addView(bottomLetters)

        val punctuation = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        addKey(punctuation, ",") { commit(it) }
        addActionKey(punctuation, "Space") { commit(" ") }
        addKey(punctuation, ".") { commit(it) }
        addActionKey(punctuation, "Enter") { performEnterAction() }
        root.addView(punctuation)

        return root
    }

    override fun onStartInput(attribute: EditorInfo, restarting: Boolean) {
        super.onStartInput(attribute, restarting)
        inputGeneration++
        stopGenerationAnimation()
        clearPendingCorrection()
        passwordField = isPasswordInput(attribute.inputType)
        updateSuggestionAvailability()
    }

    override fun onStartInputView(info: EditorInfo, restarting: Boolean) {
        super.onStartInputView(info, restarting)
        clearPendingCorrection()
        passwordField = isPasswordInput(info.inputType)
        updateSuggestionAvailability()
    }

    private fun updateSuggestionAvailability() {
        if (!::improveButton.isInitialized || !::statusView.isInitialized) return
        improveButton.isEnabled = !passwordField
        applyButton.isEnabled = !passwordField
        statusView.text = when {
            passwordField -> "Suggestions disabled in password fields"
            ApiClient.getToken(this).isNullOrBlank() -> "Sign in to use suggestions"
            else -> "WriteFlow suggestions are manual"
        }
    }

    private fun isPasswordInput(inputType: Int): Boolean {
        val inputClass = inputType and InputType.TYPE_MASK_CLASS
        val variation = inputType and InputType.TYPE_MASK_VARIATION
        return when (inputClass) {
            InputType.TYPE_CLASS_TEXT ->
                variation == InputType.TYPE_TEXT_VARIATION_PASSWORD ||
                    variation == InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD ||
                    variation == InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            InputType.TYPE_CLASS_NUMBER -> variation == InputType.TYPE_NUMBER_VARIATION_PASSWORD
            else -> false
        }
    }

    private fun improveText() {
        if (passwordField) return
        val token = ApiClient.getToken(this)
        if (token.isNullOrBlank()) {
            statusView.text = "Sign in through WriteFlow AI first"
            startActivity(
                Intent(this, MainActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            )
            return
        }

        val connection = currentInputConnection
        if (connection == null) {
            statusView.text = "No text field is active"
            return
        }

        val selected = connection.getSelectedText(0)?.toString().orEmpty()
        val requestGeneration = inputGeneration
        val hasSelection = selected.isNotEmpty()
        val beforeAnchor = connection.getTextBeforeCursor(64, 0)?.toString()
        val afterAnchor = connection.getTextAfterCursor(64, 0)?.toString()
        if (beforeAnchor == null || afterAnchor == null) {
            statusView.text = "This text field does not support suggestions"
            return
        }

        val before: String
        val after: String
        val textToImprove: String
        if (hasSelection) {
            before = ""
            after = ""
            textToImprove = selected
        } else {
            val beforeCursor = connection.getTextBeforeCursor(MAX_CONTEXT_LENGTH / 2, 0)?.toString()
            val afterCursor = connection.getTextAfterCursor(MAX_CONTEXT_LENGTH / 2, 0)?.toString()
            if (beforeCursor == null || afterCursor == null) {
                statusView.text = "This text field does not support suggestions"
                return
            }
            before = beforeCursor
            after = afterCursor

            val start = before.lastIndexOfAny(SENTENCE_ENDINGS) + 1
            val endAt = after.indexOfAny(SENTENCE_ENDINGS)
            val end = if (endAt < 0) after.length else endAt + 1
            if ((start == 0 && before.length == MAX_CONTEXT_LENGTH / 2 && endAt < 0 &&
                    after.length == MAX_CONTEXT_LENGTH / 2) ||
                (start == 0 && before.length == MAX_CONTEXT_LENGTH / 2)
            ) {
                statusView.text = "Select a shorter passage to improve"
                return
            }
            textToImprove = before.substring(start) + after.substring(0, end)
        }

        if (textToImprove.isBlank()) {
            statusView.text = "Select or type text first"
            return
        }
        if (textToImprove.length > MAX_CONTEXT_LENGTH) {
            statusView.text = "Select a shorter passage to improve"
            return
        }

        improveButton.isEnabled = false
        clearPendingCorrection()
        statusView.text = "Improving..."
        startGenerationAnimation()
        CoroutineScope(Dispatchers.Main).launch {
            try {
                val result = ApiClient.checkText(token, textToImprove)
                result.onSuccess { (corrected, _) ->
                    if (requestGeneration != inputGeneration || passwordField) {
                        statusView.text = "Text field changed; try again"
                        return@onSuccess
                    }
                    val activeConnection = currentInputConnection
                    val unchanged = activeConnection != null &&
                        activeConnection.getTextBeforeCursor(64, 0)?.toString() == beforeAnchor &&
                        activeConnection.getTextAfterCursor(64, 0)?.toString() == afterAnchor &&
                        if (hasSelection) {
                            activeConnection?.getSelectedText(0)?.toString() == selected
                        } else {
                            activeConnection?.getTextBeforeCursor(MAX_CONTEXT_LENGTH / 2, 0)?.toString() == before &&
                                activeConnection.getTextAfterCursor(MAX_CONTEXT_LENGTH / 2, 0)?.toString() == after
                        }
                    if (!unchanged) {
                        statusView.text = "Text changed; try again"
                        return@onSuccess
                    }
                    pendingCorrection = PendingCorrection(
                        corrected = corrected,
                        selectedText = selected.takeIf { hasSelection },
                        before = before,
                        after = after,
                        beforeAnchor = beforeAnchor,
                        afterAnchor = afterAnchor,
                        beforeReplaceLength = if (hasSelection) 0 else before.length -
                            (before.lastIndexOfAny(SENTENCE_ENDINGS) + 1),
                        afterReplaceLength = if (hasSelection) 0 else {
                            val endAt = after.indexOfAny(SENTENCE_ENDINGS)
                            if (endAt < 0) after.length else endAt + 1
                        }
                    )
                    applyButton.visibility = View.VISIBLE
                    dismissButton.visibility = View.VISIBLE
                    statusView.text = "Review suggestion, then tap Apply"
                }.onFailure {
                    statusView.text = it.message ?: "Could not improve text"
                }
            } finally {
                stopGenerationAnimation()
                improveButton.isEnabled = !passwordField
            }
        }
    }

    private fun startGenerationAnimation() {
        generationAnimator?.cancel()
        generationMark.visibility = View.VISIBLE
        generationAnimator = ObjectAnimator.ofFloat(generationMark, "rotation", 0f, 360f).apply {
            duration = 900
            repeatCount = ValueAnimator.INFINITE
            interpolator = LinearInterpolator()
            start()
        }
    }

    private fun stopGenerationAnimation() {
        generationAnimator?.cancel()
        generationAnimator = null
        if (::generationMark.isInitialized) {
            generationMark.rotation = 0f
            generationMark.visibility = View.GONE
        }
    }

    private fun applyCorrection() {
        val pending = pendingCorrection ?: return
        val connection = currentInputConnection
        if (connection == null) {
            clearPendingCorrection("Text field is no longer active")
            return
        }

        val textIsUnchanged = connection.getTextBeforeCursor(64, 0)?.toString() == pending.beforeAnchor &&
            connection.getTextAfterCursor(64, 0)?.toString() == pending.afterAnchor &&
            (pending.selectedText?.let { connection.getSelectedText(0)?.toString() == it } ?: (
                connection.getTextBeforeCursor(MAX_CONTEXT_LENGTH / 2, 0)?.toString() == pending.before &&
                    connection.getTextAfterCursor(MAX_CONTEXT_LENGTH / 2, 0)?.toString() == pending.after
                ))
        if (!textIsUnchanged) {
            clearPendingCorrection("Text changed; run Improve again")
            return
        }

        if (pending.selectedText == null) {
            connection.deleteSurroundingText(
                pending.beforeReplaceLength,
                pending.afterReplaceLength
            )
        }
        connection.commitText(pending.corrected, 1)
        clearPendingCorrection("Suggestion applied")
    }

    private fun clearPendingCorrection(message: String? = null) {
        pendingCorrection = null
        if (::applyButton.isInitialized) applyButton.visibility = View.GONE
        if (::dismissButton.isInitialized) dismissButton.visibility = View.GONE
        if (message != null && ::statusView.isInitialized) statusView.text = message
    }

    private fun performEnterAction() {
        val action = currentInputEditorInfo?.imeOptions?.and(EditorInfo.IME_MASK_ACTION)
            ?: EditorInfo.IME_ACTION_NONE
        if (action != EditorInfo.IME_ACTION_NONE && action != EditorInfo.IME_ACTION_UNSPECIFIED) {
            currentInputConnection?.performEditorAction(action)
        } else {
            currentInputConnection?.commitText("\n", 1)
        }
    }

    private fun commit(key: String) {
        val text = if (shifted) key.uppercase() else key
        currentInputConnection?.commitText(text, 1)
        if (shifted) {
            shifted = false
            if (::statusView.isInitialized && !passwordField) {
                statusView.text = "WriteFlow suggestions are manual"
            }
        }
    }

    private fun addRow(parent: LinearLayout, keys: List<String>, onKey: (String) -> Unit) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        keys.forEach { key -> addKey(row, key, onKey) }
        parent.addView(row)
    }

    private fun addKey(parent: LinearLayout, label: String, onClick: (String) -> Unit) {
        val button = Button(this).apply {
            text = label
            isAllCaps = false
            setPadding(0, 0, 0, 0)
            setOnClickListener { onClick(label) }
        }
        parent.addView(button, LinearLayout.LayoutParams(0, dp(46), 1f))
    }

    private fun addActionKey(parent: LinearLayout, label: String, onClick: () -> Unit) {
        val button = Button(this).apply {
            text = label
            isAllCaps = false
            setPadding(dp(2), 0, dp(2), 0)
            setOnClickListener { onClick() }
        }
        parent.addView(button, LinearLayout.LayoutParams(0, dp(46), 1.5f))
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private data class PendingCorrection(
        val corrected: String,
        val selectedText: String?,
        val before: String,
        val after: String,
        val beforeAnchor: String,
        val afterAnchor: String,
        val beforeReplaceLength: Int,
        val afterReplaceLength: Int
    )

    companion object {
        private const val MAX_CONTEXT_LENGTH = 5000
        private val SENTENCE_ENDINGS = charArrayOf('.', '!', '?', '\n')
    }
}
