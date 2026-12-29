package tv.squareeyes.app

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
 * Square Eyes: a thin shell around the web page.
 *
 * Everything you see (channels, player, TV guide) is the web page, so new
 * channels and fixes arrive without reinstalling this app. The shell adds what
 * a browser on a TV cannot: the whole screen, sound without a first press,
 * the screen kept on, the remote's Back button, and a waiting screen when the
 * TV has no internet yet.
 */
class MainActivity : ComponentActivity() {

    private companion object {
        const val TAG = "SquareEyes"
        const val RETRY_MS = 6000L
        val SCREEN_BLUE = Color.rgb(0x36, 0x40, 0x8A)
    }

    private lateinit var rootView: FrameLayout
    private lateinit var webView: WebView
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

        // Edge to edge, the page's own blue behind it, screen stays on while watching
        WindowCompat.setDecorFitsSystemWindows(window, false)
        window.setBackgroundDrawable(ColorDrawable(SCREEN_BLUE))
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        // The volume keys change the programme's sound, not the ringer
        volumeControlStream = AudioManager.STREAM_MUSIC

        hideSystemBars()

        rootView = FrameLayout(this).apply {
            setBackgroundColor(SCREEN_BLUE)
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }
        setContentView(rootView)

        webView = WebView(this).apply {
            setBackgroundColor(SCREEN_BLUE)
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            // The remote's arrows and OK button go to the page
            isFocusable = true
            isFocusableInTouchMode = true
        }
        rootView.addView(webView)
        configureWebView(webView)
        webView.requestFocus()
        webView.loadUrl(BuildConfig.APP_URL)

        // Back: leave a full-screen video, then step back inside the page (out of
        // full screen, or closing a box), then leave the app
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
            domStorageEnabled = true        // favourites, the last channel, caption choices
            databaseEnabled = true

            // The page comes from the internet: it gets no way into this device's files
            allowFileAccess = false
            allowContentAccess = false

            // Channels start with sound, with no first press needed
            mediaPlaybackRequiresUserGesture = false

            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE

            cacheMode = WebSettings.LOAD_DEFAULT
            useWideViewPort = true
            loadWithOverviewMode = true

            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false

            // Tells the page it is inside the app, and whether this is a TV
            userAgentString = userAgentString + " SquareEyesApp/" + BuildConfig.VERSION_NAME +
                if (isTelevision()) " (tv)" else ""
        }

        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)

        wv.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                // Everything stays inside the app
                return false
            }

            override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) {
                if (url != null && url.startsWith("http")) loadFailed = false
            }

            override fun onPageFinished(view: WebView, url: String?) {
                // the real page (not the "no internet" screen) loaded cleanly
                if (url != null && url.startsWith("http") && !loadFailed) offline = false
            }

            // Android 6 and later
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
            // A video asked for the whole screen: show it in place of the page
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

            // The page's own notes ("SQE: ...") go to the device log under one tag
            override fun onConsoleMessage(message: ConsoleMessage): Boolean {
                val text = message.message() ?: return true
                if (text.startsWith("SQE:")) Log.i(TAG, text)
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
                  html,body{height:100%;margin:0;background:#36408a;color:#efefea;
                    font-family:sans-serif;display:flex;align-items:center;justify-content:center;text-align:center}
                  h1{font-size:26px;margin:0 0 10px} p{font-size:17px;color:#c9cdea;margin:6px 0}
                  .dot{display:inline-block;width:12px;height:12px;background:#f0cf6b;
                    margin-top:22px;animation:b 1.2s infinite}
                  @keyframes b{50%{opacity:.2}}
                </style></head><body><div>
                  <h1>No internet connection</h1>
                  <p>Square Eyes will start as soon as the connection is back.</p>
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

    // Leaving for the home screen must stop the sound; coming back picks the channel up again
    override fun onPause() {
        super.onPause()
        webView.evaluateJavascript("window.sqeApp&&sqeApp('pause')", null)
        webView.onPause()
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        webView.evaluateJavascript("window.sqeApp&&sqeApp('resume')", null)
        webView.requestFocus()
        hideSystemBars()
    }

    override fun onDestroy() {
        handler.removeCallbacks(retry)
        if (::webView.isInitialized) {
            (webView.parent as? ViewGroup)?.removeView(webView)
            webView.destroy()
        }
        super.onDestroy()
    }
}
