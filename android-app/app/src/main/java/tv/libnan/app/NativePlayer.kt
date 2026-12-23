package tv.libnan.app

import android.content.pm.ActivityInfo
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.Gravity
import android.view.SurfaceView
import android.view.View
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.activity.ComponentActivity
import androidx.annotation.OptIn
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.Timeline
import androidx.media3.common.TrackSelectionOverride
import androidx.media3.common.Tracks
import androidx.media3.common.VideoSize
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.datasource.HttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.hls.HlsMediaSource
import kotlin.math.roundToInt

/**
 * Android's own video player, drawn underneath the (then transparent) web page.
 *
 * The page stays in charge: it picks the source, decides when to give up on one
 * and draws every control. It calls [Bridge] as window.LibnanNative and hears
 * back through window.__libnan(token, type, a, b). If this player cannot play a
 * source, the page falls back to its own web player.
 */
@OptIn(UnstableApi::class)
class NativePlayer(
    private val activity: ComponentActivity,
    private val root: FrameLayout,
    private val webView: WebView,
    private val userAgent: String
) {
    private companion object {
        const val TAG = "LibnanTV"
        const val BRIDGE_VERSION = 1
        const val TICK_MS = 500L
        const val NET_TIMEOUT_MS = 8000
    }

    private val main = Handler(Looper.getMainLooper())
    private val surface = SurfaceView(activity).apply { visibility = View.GONE }
    private var player: ExoPlayer? = null

    // the source being played, as the page numbered it; 0 = nothing
    private var token = 0
    private var firstFrame = false
    private var saidReady = false
    private var saidPlaying = false
    private var pausedByUser = false
    private var heldByApp = false          // paused because the app went to the background
    private var levels: List<Pair<Tracks.Group, Int>> = emptyList()

    // where the page wants the picture, as fractions of the window
    private var fx = 0f
    private var fy = 0f
    private var fw = 1f
    private var fh = 1f
    private var aspect = 16f / 9f

    @Volatile private var positionMs = 0L

    private val tick = object : Runnable {
        override fun run() {
            val p = player ?: return
            // absolute time inside the broadcast: keeps rising while the picture moves,
            // even when the live window slides forward underneath it
            positionMs = p.contentPosition + windowStart(p)
            main.postDelayed(this, TICK_MS)
        }
    }

    init {
        root.addView(surface, 0, FrameLayout.LayoutParams(1, 1))
        root.addOnLayoutChangeListener { _, l, t, r, b, ol, ot, or, ob ->
            if (r - l != or - ol || b - t != ob - ot) root.post { layoutSurface() }
        }
    }

    // ── what the page can call ──────────────────────────────
    inner class Bridge {
        @JavascriptInterface fun version(): Int = BRIDGE_VERSION

        @JavascriptInterface
        fun play(url: String, token: Int, muted: Boolean) = onMain {
            if (url.startsWith("https://") || url.startsWith("http://")) open(url, token, muted)
        }

        @JavascriptInterface fun stop() = onMain { release() }
        @JavascriptInterface fun pause() = onMain { pausedByUser = true; player?.pause() }
        @JavascriptInterface fun resume() = onMain { pausedByUser = false; toLiveEdge() }
        @JavascriptInterface fun mute(on: Boolean) = onMain { player?.volume = if (on) 0f else 1f }
        @JavascriptInterface fun quality(index: Int) = onMain { chooseLevel(index) }
        /** Seconds; read by the page every 2 s to notice a frozen picture. */
        @JavascriptInterface fun position(): Double = positionMs / 1000.0

        @JavascriptInterface
        fun place(x: Double, y: Double, w: Double, h: Double) = onMain {
            fx = x.toFloat(); fy = y.toFloat(); fw = w.toFloat(); fh = h.toFloat()
            layoutSurface()
        }

        @JavascriptInterface
        fun sideways(on: Boolean) = onMain {
            activity.requestedOrientation =
                if (on) ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                else ActivityInfo.SCREEN_ORIENTATION_SENSOR
        }
    }

    /** Page calls arrive on a background thread; only our own page may use them. */
    private fun onMain(block: () -> Unit) {
        main.post {
            val home = Uri.parse(BuildConfig.APP_URL).host
            if (Uri.parse(webView.url ?: "").host == home) {
                try { block() } catch (e: RuntimeException) {
                    Log.w(TAG, "native player: ${e.message}")
                    say("error", "\"bridge\"", "0")
                }
            }
        }
    }

    private fun say(type: String, a: String = "null", b: String = "null") {
        if (token != 0) webView.evaluateJavascript("window.__libnan&&__libnan($token,'$type',$a,$b)", null)
    }

    // ── playback ────────────────────────────────────────────
    private fun open(url: String, newToken: Int, muted: Boolean) {
        release()
        token = newToken
        firstFrame = false; saidReady = false; saidPlaying = false
        pausedByUser = false; heldByApp = false
        levels = emptyList()
        aspect = 16f / 9f

        val http = DefaultHttpDataSource.Factory()
            .setUserAgent(userAgent)
            .setAllowCrossProtocolRedirects(true)
            .setConnectTimeoutMs(NET_TIMEOUT_MS)
            .setReadTimeoutMs(NET_TIMEOUT_MS)
        val item = MediaItem.Builder().setUri(url).setMimeType(MimeTypes.APPLICATION_M3U8).build()

        val p = ExoPlayer.Builder(activity)
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(C.USAGE_MEDIA)
                    .setContentType(C.AUDIO_CONTENT_TYPE_MOVIE)
                    .build(),
                true                                   // give way to calls and other apps
            )
            .setHandleAudioBecomingNoisy(true)
            .build()
        player = p
        p.addListener(Events(p))
        surface.visibility = View.VISIBLE
        layoutSurface()
        p.setVideoSurfaceView(surface)
        p.volume = if (muted) 0f else 1f
        p.setMediaSource(HlsMediaSource.Factory(http).createMediaSource(item))
        p.playWhenReady = true
        p.prepare()
        main.post(tick)
    }

    private fun release() {
        main.removeCallbacks(tick)
        token = 0
        player?.release()
        player = null
        surface.visibility = View.GONE
    }

    private inner class Events(private val p: ExoPlayer) : Player.Listener {
        private val current get() = player === p

        override fun onTimelineChanged(timeline: Timeline, reason: Int) {
            if (current && !timeline.isEmpty && !saidReady &&
                reason == Player.TIMELINE_CHANGE_REASON_SOURCE_UPDATE) {
                saidReady = true
                say("ready")
            }
        }

        override fun onRenderedFirstFrame() {
            if (current) { firstFrame = true; checkPlaying() }
        }

        override fun onPlaybackStateChanged(state: Int) {
            if (!current) return
            when (state) {
                Player.STATE_BUFFERING -> { if (saidPlaying) { saidPlaying = false; say("waiting") } }
                Player.STATE_READY -> checkPlaying()
                Player.STATE_ENDED -> say("error", "\"ended\"", "0")
                else -> Unit
            }
        }

        override fun onPlayWhenReadyChanged(playWhenReady: Boolean, reason: Int) {
            if (!current || heldByApp) return
            if (!playWhenReady) { saidPlaying = false; say("paused") } else checkPlaying()
        }

        override fun onVideoSizeChanged(size: VideoSize) {
            if (!current || size.width == 0 || size.height == 0) return
            aspect = size.width * size.pixelWidthHeightRatio / size.height
            layoutSurface()
            say("size", size.width.toString(), size.height.toString())
        }

        override fun onTracksChanged(tracks: Tracks) {
            if (!current) return
            val best = LinkedHashMap<Int, Pair<Tracks.Group, Int>>()     // height -> best track of that height
            for (g in tracks.groups) {
                if (g.type != C.TRACK_TYPE_VIDEO) continue
                for (i in 0 until g.length) {
                    val f = g.getTrackFormat(i)
                    if (f.height <= 0 || !g.isTrackSupported(i)) continue
                    val had = best[f.height]
                    if (had == null || f.bitrate > had.first.getTrackFormat(had.second).bitrate) best[f.height] = g to i
                }
            }
            val sorted = best.toSortedMap()
            if (sorted.values.map { it.second } != levels.map { it.second }) {
                levels = sorted.values.toList()
                say("levels", sorted.keys.joinToString(",", "[", "]"))
            } else levels = sorted.values.toList()
            checkPlaying()                                               // radio has no picture to wait for
        }

        override fun onPlayerError(error: PlaybackException) {
            if (!current) return
            // fell too far behind the live edge (slow network, long pause): just rejoin it
            if (error.errorCode == PlaybackException.ERROR_CODE_BEHIND_LIVE_WINDOW) { toLiveEdge(); return }
            val cause = generateSequence<Throwable>(error) { it.cause }
                .filterIsInstance<HttpDataSource.InvalidResponseCodeException>().firstOrNull()
            val kind = when {
                cause != null -> "http"
                error.errorCode == PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED ||
                    error.errorCode == PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT -> "network"
                else -> "decode"
            }
            Log.i(TAG, "native player error ${error.errorCodeName} ${cause?.responseCode ?: ""}")
            say("error", "\"$kind\"", (cause?.responseCode ?: error.errorCode).toString())
        }

        private fun checkPlaying() {
            if (saidPlaying || p.playbackState != Player.STATE_READY || !p.playWhenReady) return
            val hasPicture = p.currentTracks.isTypeSelected(C.TRACK_TYPE_VIDEO)
            if (hasPicture && !firstFrame) return
            saidPlaying = true
            say("playing")
        }
    }

    private fun toLiveEdge() {
        val p = player ?: return
        p.seekToDefaultPosition()
        if (p.playbackState == Player.STATE_IDLE) p.prepare()
        p.play()
    }

    private fun chooseLevel(index: Int) {
        val p = player ?: return
        val b = p.trackSelectionParameters.buildUpon().clearOverridesOfType(C.TRACK_TYPE_VIDEO)
        levels.getOrNull(index)?.let { (g, i) ->
            b.setOverrideForType(TrackSelectionOverride(g.mediaTrackGroup, i))
        }
        p.trackSelectionParameters = b.build()
    }

    private fun windowStart(p: ExoPlayer): Long {
        val t = p.currentTimeline
        if (t.isEmpty) return 0
        val start = t.getWindow(p.currentMediaItemIndex, Timeline.Window()).windowStartTimeMs
        return if (start == C.TIME_UNSET) 0 else start
    }

    // ── the picture: centred in the page's rectangle, right shape, never cropped ──
    private fun layoutSurface() {
        val rw = root.width; val rh = root.height
        if (rw == 0 || rh == 0) return
        val boxW = fw * rw; val boxH = fh * rh
        if (boxW < 2 || boxH < 2) return
        var w = boxW; var h = boxW / aspect
        if (h > boxH) { h = boxH; w = boxH * aspect }
        val lp = FrameLayout.LayoutParams(w.roundToInt(), h.roundToInt(), Gravity.TOP or Gravity.START)
        lp.leftMargin = (fx * rw + (boxW - w) / 2).roundToInt()
        lp.topMargin = (fy * rh + (boxH - h) / 2).roundToInt()
        surface.layoutParams = lp
    }

    // ── app lifecycle ───────────────────────────────────────
    fun onAppPaused() {
        val p = player ?: return
        if (p.playWhenReady) { heldByApp = true; p.pause() }
    }

    fun onAppResumed() {
        if (!heldByApp) return
        if (!pausedByUser) toLiveEdge()
        heldByApp = false
    }

    fun destroy() = release()
}
