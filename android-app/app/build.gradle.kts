plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// The page the app shows. CI overrides it (-PappUrl=...) to test a branch in an
// emulator before it goes live; normal builds load the live site.
val appUrl: String = (project.findProperty("appUrl") as String?)
    ?: "https://battbox.github.io/Battbox/libnan-tv.html"

android {
    namespace = "tv.libnan.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "tv.libnan.app"
        minSdk = 21
        targetSdk = 34
        versionCode = 4
        versionName = "3.1"
        buildConfigField("String", "APP_URL", "\"$appUrl\"")
    }

    // Every build is signed with the same key (kept in the repo), so a newer APK
    // installs straight over an older one on the TV instead of needing an
    // uninstall first. This is a sideload key, not a Play Store key: a store
    // release would use its own private upload key.
    signingConfigs {
        getByName("debug") {
            storeFile = rootProject.file("libnantv-debug.keystore")
            storeType = "pkcs12"
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }

    // The APK that is published is the release build (not debuggable), signed with
    // the same sideload key. The debug build is only used for the emulator test.
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug")
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    buildFeatures {
        buildConfig = true
    }

    // Lint is advice for store submissions; it must not stop the sideload build.
    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.webkit:webkit:1.12.1")
    // the native video player (HLS only)
    implementation("androidx.media3:media3-exoplayer:1.4.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.4.1")
}
