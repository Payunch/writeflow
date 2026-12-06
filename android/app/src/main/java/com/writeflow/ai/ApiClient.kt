package com.writeflow.ai

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

object ApiClient {
    private val baseUrl = BuildConfig.API_BASE_URL.trimEnd('/')
    private const val PREFS = "writeflow_prefs"
    private const val KEY_TOKEN = "jwt_token"

    fun getToken(context: Context): String? =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_TOKEN, null)

    fun saveToken(context: Context, token: String) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY_TOKEN, token).apply()
    }

    fun clearToken(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().remove(KEY_TOKEN).apply()
    }

    suspend fun login(email: String, password: String): Result<String> =
        postJson("$baseUrl/auth/login", JSONObject().apply {
            put("email", email)
            put("password", password)
        }, null).mapCatching { it.getString("access_token") }

    suspend fun register(email: String, password: String, consent: Boolean): Result<String> =
        postJson("$baseUrl/auth/register", JSONObject().apply {
            put("email", email)
            put("password", password)
            put("data_improvement_consent", consent)
        }, null).mapCatching { it.getString("access_token") }

    suspend fun checkText(token: String, text: String, mode: String = "fluent"): Result<Pair<String, Int?>> =
        postJson("$baseUrl/check", JSONObject().apply {
            put("text", text)
            put("mode", mode)
        }, token).mapCatching {
            val corrected = it.getString("corrected")
            val logId = if (it.has("log_id") && !it.isNull("log_id")) it.getInt("log_id") else null
            corrected to logId
        }

    private suspend fun postJson(url: String, body: JSONObject, token: String?): Result<JSONObject> {
        if (!baseUrl.startsWith("https://", ignoreCase = true)) {
            return Result.failure(
                IllegalStateException(
                    "Configure WRITEFLOW_API_BASE_URL with the HTTPS API URL and rebuild the app."
                )
            )
        }
        return withContext(Dispatchers.IO) {
            runCatching {
                val conn = (URL("$baseUrl$url").openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 10_000
                    readTimeout = 20_000
                    setRequestProperty("Content-Type", "application/json")
                    if (token != null) setRequestProperty("Authorization", "Bearer $token")
                    doOutput = true
                }
                conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                val text = stream.bufferedReader().use { it.readText() }
                if (code !in 200..299) {
                    val detail = runCatching { JSONObject(text).optString("detail", text) }.getOrDefault(text)
                    error(detail)
                }
                JSONObject(text)
            }
        }
    }
}

