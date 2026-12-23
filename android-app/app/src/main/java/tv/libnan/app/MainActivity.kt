package tv.libnan.app

import android.annotation.SuppressLint
import android.app.UiModeManager
import android.content.Context
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.media.AudioManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.ConsoleMessage
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat

/**
 * Libnan TV — a thin shell around the web app.
 *
 * Everything the family sees (channels, player, layout) is the web page, so
 * new channels and fixes arrive without reinstalling this app. The shell adds
 * what a browser cannot: Android's own video player (see NativePlayer), full
 * screen, screen kept on, plain-http streams allowed, remote-control Back
 * handling, and a retry screen when the TV has no internet yet.
 */
class MainActivity : ComponentActivity() {

    private companion object {
        const val TAG = "LibnanTV"
        const val RETRY_MS = 6000L
    }

    private lateinit var rootView: FrameLayout
    private lateinit var webView: WebView
    private var nativePlayer: NativePlayer? = null
    private var customView: View? = null
    private var customViewCallback: WebChromeClient.CustomViewCallback? = null

    private val handler = Handler(Looper.getMainLooper())
    private var offline = false        // the "no internet" screen is showing
    private var loadFailed = false     // the page load in progress hit an error
    private val retry = Runnable {
        if (::webView.isInitialized) webView.loadUrl(BuildConfig.APP_URL)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Edge-to-edge, black background, screen stays on during playback
        WindowCompat.setDecorFitsSystemWindows(window, false)
        window.setBackgroundDrawable(ColorDrawable(Color.BLACK))
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        // Hardware volume keys control media volume (not ringer)
        volumeControlStream = AudioManager.STREAM_MUSIC

        hideSystemBars()

        rootView = FrameLayout(this).apply {
            setBackgroundColor(Color.BLACK)
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }
        setContentView(rootView)

        webView = WebView(this).apply {
            // see-through, so the native player's picture can show underneath;
            // the page paints its own background whenever it is not playing
            setBackgroundColor(Color.TRANSPARENT)
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            // The remote's D-pad and OK button go to the page
            isFocusable = true
            isFocusableInTouchMode = true
        }
        rootView.addView(webView)
        val browserAgent = webView.settings.userAgentString      // before our own tag is added
        configureWebView(webView)
        try {
            nativePlayer = NativePlayer(this, rootView, webView, browserAgent).also {
                webView.addJavascriptInterface(it.Bridge(), "LibnanNative")
            }
        } catch (e: RuntimeException) {
            Log.w(TAG, "native player unavailable, the web player will be used: ${e.message}")
        }
        webView.requestFocus()
        webView.loadUrl(BuildConfig.APP_URL)

        // Back: leave fullscreen video -> step back inside the web app -> leave the app
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                when {
                    customView != null ->
                        (webView.webChromeClient as? WebChromeClient)?.onHideCustomView()
                    !offline && webView.canGoBack() -> webView.goBack()
                    else -> {
                        isEnabled = false
                        onBackPressedDispatcher.onBackPressed()
                    }
                }
            }
        })
    }

    /** True on Android TV, Google TV and Fire TV. */
    private fun isTelevision(): Boolean {
        val uiMode = getSystemService(Context.UI_MODE_SERVICE) as? UiModeManager
        if (uiMode?.currentModeType == Configuration.UI_MODE_TYPE_TELEVISION) return true
        val pm = packageManager
        return pm.hasSystemFeature(PackageManager.FEATURE_LEANBACK) ||
            pm.hasSystemFeature("amazon.hardware.fire_tv")
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWebView(wv: WebView) {
        wv.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true

            // Don't expose local file system to a remote page
            allowFileAccess = false
            allowContentAccess = false

            // HLS streams autoplay without user gesture
            mediaPlaybackRequiresUserGesture = false

            // Some live channels are HTTP not HTTPS - allow mixed content
            mixedContentMode = WebSettings.MIXED_CONTENT_ALWAYS_ALLOW

            cacheMode = WebSettings.LOAD_DEFAULT
            useWideViewPort = true
            loadWithOverviewMode = true

            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false

            // Tell the page it is inside the app, and whether this is a TV:
            // it switches to the big-screen layout for "(tv)".
            userAgentString = userAgentString + " LibnanTV/" + BuildConfig.VERSION_NAME +
                if (isTelevision()) " (tv)" else ""
        }

        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)

        wv.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                // Stay in the WebView for everything
                return false
            }

            override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) {
                if (url != null && url.startsWith("http")) loadFailed = false
            }

            override fun onPageFinished(view: WebView, url: String?) {
                // the real page (not the "no internet" screen) loaded cleanly
                if (url != null && url.startsWith("http") && !loadFailed) offline = false
            }

            // Android 6+
            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) {
                    loadFailed = true
                    showOffline()
                }
            }

            // Android 5
            @Deprecated("Deprecated in Java")
            override fun onReceivedError(view: WebView, errorCode: Int, description: String?, failingUrl: String?) {
                if (failingUrl == BuildConfig.APP_URL) {
                    loadFailed = true
                    showOffline()
                }
            }
        }

        wv.webChromeClient = object : WebChromeClient() {
            // HTML5 video requested fullscreen -> swap WebView for the video view
            override fun onShowCustomView(view: View, callback: CustomViewCallback) {
                if (customView != null) {
                    callback.onCustomViewHidden()
                    return
                }
                customView = view
                customViewCallback = callback
                rootView.addView(
                    view,
                    FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT
                    )
                )
                webView.visibility = View.GONE
                requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                hideSystemBars()
            }

            override fun onHideCustomView() {
                customView?.let { rootView.removeView(it) }
                customView = null
                webView.visibility = View.VISIBLE
                webView.requestFocus()
                customViewCallback?.onCustomViewHidden()
                customViewCallback = null
                requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR
                hideSystemBars()
            }

            // Auto-grant any media permissions the page asks for
            override fun onPermissionRequest(request: PermissionRequest) {
                request.grant(request.resources)
            }

            // Page diagnostics ("LTV: ...") go to logcat under one tag
            override fun onConsoleMessage(message: ConsoleMessage): Boolean {
                val text = message.message() ?: return true
                if (text.startsWith("LTV:")) Log.i(TAG, text)
                return true
            }
        }
    }

    /**
     * The page could not be loaded (TV just switched on, Wi-Fi not up yet).
     * Show a plain message and keep trying, so nobody has to find a reload
     * button with a remote.
     */
    private fun showOffline() {
        handler.removeCallbacks(retry)
        if (!offline) {
            offline = true
            val html = """
                <!DOCTYPE html><html><head><meta charset="utf-8">
                <meta name="viewport" content="width=device-width, initial-scale=1">
                <style>
                  html,body{height:100%;margin:0;background:#0f231d;color:#f5eddd;
                    font-family:sans-serif;display:flex;align-items:center;justify-content:center;text-align:center}
                  h1{font-size:26px;margin:0 0 10px} p{font-size:17px;color:#a3baae;margin:6px 0}
                  .ar{font-size:22px;color:#f5eddd;direction:rtl}
                  .dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:#ffc33c;
                    margin-top:22px;animation:b 1.2s infinite}
                  @keyframes b{50%{opacity:.2}}
                </style></head><body><div>
                  <h1>No internet connection</h1>
                  <p class="ar">لا يوجد اتصال بالإنترنت</p>
                  <p>Libnan TV will start as soon as the connection is back.</p>
                  <div class="dot"></div>
                </div></body></html>
            """.trimIndent()
            webView.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null)
        }
        handler.postDelayed(retry, RETRY_MS)
    }

    private fun hideSystemBars() {
        val controller = WindowInsetsControllerCompat(window, window.decorView)
        controller.hide(WindowInsetsCompat.Type.systemBars())
        controller.systemBarsBehavior =
            WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) hideSystemBars()
    }

    override fun onPause() {
        super.onPause()
        nativePlayer?.onAppPaused()
        webView.onPause()
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        nativePlayer?.onAppResumed()
        webView.requestFocus()
        hideSystemBars()
    }

    override fun onDestroy() {
        handler.removeCallbacks(retry)
        nativePlayer?.destroy()
        if (::webView.isInitialized) {
            (webView.parent as? ViewGroup)?.removeView(webView)
            webView.destroy()
        }
        super.onDestroy()
    }
}
