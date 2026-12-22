# Stream Sync Report

**Generated:** 2026-12-22 22:06 UTC
**Validation:** playlist + segment + CORS check, as the app loads them
**Run time:** 33s

- **Channels with a verified source:** 140 of 182
- **Verified sources in total:** 209
- **Channels with nothing verified:** 42

- **Channels whose source list changed:** 16

## ⚠️ Channels whose every URL was rejected

Their old list was kept untouched so the tile is not empty, but it needs a look — the `src` ID is probably wrong, or the URLs belong to another broadcaster.

- Rotana Drama (`rotana-drama`)
- Rotana Comedy (`rotana-comedy`)

## Channels with nothing verified

They stay in the app (the stream may only be blocked for the GitHub runner) and show an amber dot.

| Channel | Sources kept | Why the best one failed |
|---|---|---|
| NBN (`nbn`) | 1 | HTTP 403 (with and without our Origin) |
| Tele Liban (`teleliban`) | 2 | HTTP 401 (with and without our Origin) |
| Alhurra (`alhurra`) | 4 | rendition: HTTP 404 |
| Al Mashhad (`almashhad`) | 1 | HTTP 400 |
| Rotana Drama (`rotana-drama`) | 1 | no candidates |
| Rotana Comedy (`rotana-comedy`) | 1 | no candidates |
| MBC Max (`mbc-max`) | 2 | HTTP 403 (with and without our Origin) |
| Rotana Khalijia (`rotana-khalijia`) | 1 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Nogoum FM TV (`nogoum`) | 1 | HTTP 403 (with and without our Origin) |
| Wanasah (`wanasah`) | 1 | segment: HTTP 404 |
| Arabica TV (`arabica`) | 1 | HTTP 500 |
| Dijlah Tarab (`dijlah-tarab`) | 1 | timeout |
| Spacetoon (`spacetoon`) | 3 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Majid (`majid`) | 2 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Abu Dhabi Sport 1 (`ad-sport1`) | 1 | [Errno -2] Name or service not known |
| Abu Dhabi Sport 2 (`ad-sport2`) | 3 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Dubai Sports 1 (`dubai-sp1`) | 1 | [Errno -2] Name or service not known |
| Dubai Sports 2 (`dubai-sp2`) | 1 | [Errno -2] Name or service not known |
| Dubai Sports 3 (`dubai-sp3`) | 1 | [Errno -2] Name or service not known |
| Dubai Racing (`dubai-racing`) | 1 | [Errno -2] Name or service not known |
| Alkass One (`alkass1`) | 2 | HTTP 403 (with and without our Origin) |
| Alkass Two (`alkass2`) | 2 | HTTP 403 (with and without our Origin) |
| Alkass Three (`alkass3`) | 2 | HTTP 403 (with and without our Origin) |
| Alkass Four (`alkass4`) | 2 | HTTP 403 (with and without our Origin) |
| Al Nahar (`alnahar`) | 1 | [Errno -3] Temporary failure in name resolution |
| Al Nahar Drama (`alnahar-drama`) | 1 | [Errno -3] Temporary failure in name resolution |
| Abu Dhabi TV (`ad-aloula`) | 3 | [Errno -2] Name or service not known |
| Emirates Channel (`emirates`) | 2 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Dubai TV (`dubai-tv`) | 2 | [Errno -2] Name or service not known |
| Sama Dubai (`sama-dubai`) | 1 | [Errno -2] Name or service not known |
| Dubai One (`dubai-one`) | 1 | [Errno -2] Name or service not known |
| Dubai Zaman (`dubai-zaman`) | 1 | [Errno -2] Name or service not known |
| Ajman TV (`ajman-tv`) | 1 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Al Aan TV (`al-aan`) | 1 | HTTP 403 (with and without our Origin) |
| Roya TV (`roya`) | 2 | not an HLS playlist |
| Al Sumaria (`alsumaria`) | 2 | [Errno -2] Name or service not known |
| Al Rafidain (`al-rafidain`) | 1 | timed out |
| Falestinona (`falestinona`) | 1 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Orient News (`orient-news`) | 2 | [Errno -2] Name or service not known |
| Al Jazeera Documentary (`ajd`) | 5 | HTTP 404 |
| Nat Geo Abu Dhabi (`natgeo-ad`) | 1 | [Errno -2] Name or service not known |
| Noor Dubai (`noor-dubai`) | 1 | [Errno -2] Name or service not known |

## Channels that only play through the device's own player

Live, but not loadable by the web player — the app switches to the native HLS player for these (Android / Fire TV app, iPhone, recent Chrome).

| Channel | Reason |
|---|---|
| OTV Lebanon (`otv-lb`) | no CORS headers |

## Removed this run

| Channel | URL | Reason |
|---|---|---|
| `rotana-cinema` | `https://rotana.hibridcdn.net/rotananet/cinema_net-7Y83PP5adWixDF93/pla` | needs a custom Referer/User-Agent |
| `rotana-clip` | `https://rotana.hibridcdn.net/rotananet/clip_net-7Y83PP5adWixDF93/playl` | needs a custom Referer/User-Agent |
| `rotana-music` | `https://rotana.hibridcdn.net/rotananet/music_net-7Y83PP5adWixDF93/play` | needs a custom Referer/User-Agent |
| `rotana-khalijia` | `https://rotana.hibridcdn.net/rotananet/khaleejiya_net-7Y83PP5adWixDF93` | needs a custom Referer/User-Agent |

## Per-channel detail

| Channel | Verified | Kept | Best | New | Sources |
|---|---|---|---|---|---|
| `aljadeed` | 2 | 4 | ✅ plays everywhere · 540p | 0 | 📌❌ ✅ 📺 ❌ |
| `lbc` | 1 | 3 | 📺 TV app only (http) · 1080p | 0 | 📌❌ 📺 ❌ |
| `mtv-lb` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `otv-lb` | 1 | 2 | ⚠️ native player only · 1080p | 0 | ⚠️ ❌ |
| `nbn` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `teleliban` | 0 | 2 | ❌ no answer · 720p | 0 | ❌ ❌ |
| `lbc-sat` | 2 | 2 | ✅ plays everywhere · 540p | 0 | ✅ 📺 |
| `mayadeen` | 1 | 3 | ✅ plays everywhere · 540p | 0 | ✅ ❌ ❌ |
| `manar` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `vdl` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `red-tv` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `lana-tv` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `al-ittihad` | 1 | 2 | 📺 TV app only (http) · 576p | 0 | 📺 ❌ |
| `alwifak` | 1 | 1 | 📺 TV app only (http) · 432p | 0 | 📺 |
| `aliman` | 1 | 1 | ✅ plays everywhere · 256p | 0 | ✅ |
| `assirat` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `aljazeera` | 5 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ ✅ |
| `ajm` | 4 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ ❌ |
| `alarabiya` | 4 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ ❌ |
| `al-hadath` | 4 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ |
| `sky-news-ar` | 3 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ |
| `asharq-news` | 3 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ |
| `alaraby` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `alaraby2` | 3 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ |
| `bbc-arabic` | 3 | 3 | ✅ plays everywhere · 720p | 0 | ✅ ✅ ✅ |
| `france24` | 5 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ ✅ |
| `dw-ar` | 3 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ |
| `trt-ar` | 1 | 2 | ✅ plays everywhere · 1440p | 0 | ✅ ❌ |
| `rt-arabic` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `cgtn-arabic` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ |
| `alhurra` | 0 | 4 | ❌ no answer · 720p | 0 | ❌ ❌ ❌ ❌ |
| `alarabiya-b` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `cnbc-arabiya` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `almamlaka` | 1 | 3 | 📺 TV app only (http) · 720p | 0 | 📺 ❌ ❌ |
| `almashhad` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `al-ghad` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `al-qahera-news` | 1 | 2 | 📺 TV app only (http) · 1080p | 0 | 📺 ❌ |
| `alhiwar` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `aje` | 5 | 6 | ✅ plays everywhere · 1080p | 1 | ✅ ✅ ✅ ✅ ✅ ❌ |
| `mbc1` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `mbc-drama` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `mbc4` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `mbc5` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `mbc2` | 1 | 2 | 📺 TV app only (http) · 576p | 0 | 📺 ❌ |
| `mbc-action` | 2 | 3 | 📺 TV app only (http) · 1080p | 0 | 📺 📺 ❌ |
| `mbc-iraq` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `bab-al-hara` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `maraya` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `aflam` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `rotana-cinema` | 1 | 1 | ✅ plays everywhere · 540p | 0 | ✅ |
| `rotana-classic` | 1 | 3 | ✅ plays everywhere · 540p | 0 | ✅ ❌ ❌ |
| `zee-alwan` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `ifilm-ar` | 1 | 3 | ✅ plays everywhere | 0 | ✅ ❌ ❌ |
| `rotana-drama` | 0 | 1 |  | 0 |  |
| `rotana-comedy` | 0 | 1 |  | 0 |  |
| `mbc-max` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `mbc-bollywood` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `fairuz` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `aghani` | 1 | 1 | ✅ plays everywhere · 1084p | 0 | ✅ |
| `one-tv` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `mfm` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `onefm` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `senses` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `rotana-clip` | 1 | 1 | ✅ plays everywhere · 540p | 0 | ✅ |
| `rotana-music` | 1 | 1 | ✅ plays everywhere · 540p | 0 | ✅ |
| `rotana-khalijia` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `tarab` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `mbc-mood` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `mazzika` | 1 | 1 | 📺 TV app only (http) · 576p | 0 | 📺 |
| `nogoum` | 0 | 1 | ❌ no answer · 672p | 0 | ❌ |
| `falastini` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `wanasah` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `arabica` | 0 | 1 | ❌ no answer · 720p | 0 | ❌ |
| `dijlah-tarab` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `spacetoon` | 0 | 3 | ❌ no answer | 0 | ❌ ❌ ❌ |
| `mbc3` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ 📺 ❌ |
| `majid` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `cn-arabic` | 1 | 2 | 📺 TV app only (http) | 0 | 📺 ❌ |
| `taha` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `atfal` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `ad-sport1` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `ad-sport2` | 0 | 3 | ❌ no answer | 0 | ❌ ❌ ❌ |
| `sharjah-sp` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `ksa-sports1` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `ksa-sports2` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `iraqia-sport` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `bahrain-sports1` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `oman-sports` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `jordan-sport` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `dubai-sp1` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `dubai-sp2` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `dubai-sp3` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `dubai-racing` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `alkass1` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `alkass2` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `alkass3` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `alkass4` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `mbc-masr` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `mbc-masr2` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `mbc-masr-drama` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `cbc-egy` | 1 | 3 | 📺 TV app only (http) · 1080p | 0 | 📺 ❌ ❌ |
| `cbc-drama` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `cbc-sofra` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `dmc` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `dmc-drama` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `alnahar` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `alnahar-drama` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `alhayat` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `ad-aloula` | 0 | 3 | ❌ no answer | 0 | ❌ ❌ ❌ |
| `emirates` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `sharjah-tv` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `qatar-tv` | 2 | 4 | ✅ plays everywhere · 1008p | 0 | ✅ ✅ ❌ ❌ |
| `qatar-tv2` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `al-rayyan` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `kuwait-tv` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ |
| `bahrain-tv` | 2 | 2 | ✅ plays everywhere · 720p | 0 | ✅ 📺 |
| `oman-tv` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `dubai-tv` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `sama-dubai` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `dubai-one` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `dubai-zaman` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `ajman-tv` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `al-aan` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `saudi-tv` | 4 | 6 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ⚠️ ❌ ❌ |
| `al-ekhbariya` | 3 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ❌ |
| `saudi-alaan` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `sbc` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `thikrayat` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `thaqafiya` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `roya` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `jordan-tv` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `amman-tv` | 3 | 3 | ✅ plays everywhere · 720p | 0 | ✅ ✅ 📺 |
| `jordan-drama` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `jordan-comedy` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `al-iraqiya` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `al-iraqia-news` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `alsharqiya` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `alsharqiya-news` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `alsumaria` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `dijlah` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `utv` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `inews` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `al-rasheed` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `rudaw` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `kurdistan24` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `zagros` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `alawla` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `al-rafidain` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `palestine-tv` | 1 | 1 | ✅ plays everywhere · 360p | 0 | ✅ |
| `watan-tv` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `maan` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `palestine-alyawm` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `palestine-today` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `ajyal` | 2 | 2 | 📺 TV app only (http) · 720p | 0 | 📺 📺 |
| `al-najah` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `falestinona` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `syria-tv` | 3 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ❌ ❌ |
| `syria-al-ikhbariya` | 1 | 1 | 📺 TV app only (http) · 1080p | 0 | 📺 |
| `al-souriya` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `althania` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `halab-today` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `orient-news` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `ajd` | 0 | 5 | ❌ no answer | 0 | ❌ ❌ ❌ ❌ ❌ |
| `asharq-doc` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `asharq-discovery` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `alarabiya-programs` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `natgeo-ad` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `quran-kareem` | 4 | 6 | ✅ plays everywhere · 1080p | 1 | ✅ ✅ 📺 📺 ❌ ❌ |
| `sunna-tv` | 4 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ 📺 📺 ❌ |
| `makkah` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `iqraa` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ |
| `noor-dubai` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `noursat` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `nour-al-sharq` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `nour-al-koddass` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `noursat-en` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `charity-tv` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ 📺 |
| `ctv-coptic` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `aghapy` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `alkarma` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `koogi` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `ishtar` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |

## Legend

- ✅ plays everywhere — HTTPS, CORS headers present, playlist and video segment both load
- 📺 TV app only — plain-HTTP source: fine in the Android/Fire TV app, blocked on the https website
- ⚠️ native player only — the stream is live but the server sends no CORS headers (or refuses our Origin), so hls.js cannot load it. The app falls back to the device's own HLS player (Android / Fire TV app, iPhone, recent Chrome)
- ❌ no answer — kept as a last resort; may be geo-blocked for the GitHub runner yet fine at home
- 📌 pinned — listed under `pin` for that channel in libnan-tv.html: always tried first, never removed

Sources are tried by the app in the order listed. The app also remembers which source last worked on each device and starts there.
