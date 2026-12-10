# Proguard / R8 rules for McMurdo Map

# Preserve WebView JavaScript interface class and methods across R8 minification
-keep class com.jwidess.mcmurdomap.AndroidBridge {
    *;
}
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
-keepattributes JavascriptInterface,Annotation
