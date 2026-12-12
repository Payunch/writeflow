# WriteFlow AI release keep rules

# Keep org.json symbols used via reflection-free JSONObject calls
-keep class org.json.** { *; }

# kotlinx.coroutines
-keepclassmembers class kotlinx.coroutines.** { volatile <fields>; }
-dontwarn kotlinx.coroutines.**

# Keep Android entry points referenced only from the manifest
-keep class com.writeflow.ai.WriteFlowKeyboardService { *; }
-keep class com.writeflow.ai.ProcessTextActivity { *; }
-keep class com.writeflow.ai.MainActivity { *; }
