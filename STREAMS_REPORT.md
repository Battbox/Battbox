# Stream Sync Report

**Generated:** 2026-12-22 21:19 UTC
**Validation:** playlist + segment + CORS check, as the app loads them
**Run time:** 19s

- **Channels with a verified source:** 112 of 171
- **Verified sources in total:** 166
- **Channels with nothing verified:** 59

- **Channels whose source list changed:** 32

## Channels with nothing verified

They stay in the app (the stream may only be blocked for the GitHub runner) and show an amber dot.

| Channel | Sources kept | Why the best one failed |
|---|---|---|
| OTV Lebanon (`otv-lb`) | 2 | answers, but without CORS headers |
| NBN (`nbn`) | 1 | HTTP 403 |
| Tele Liban (`teleliban`) | 2 | HTTP 401 |
| Al Mayadeen (`mayadeen`) | 3 | not an HLS playlist |
| Red TV (`red-tv`) | 1 | rendition: IncompleteRead |
| Nabaa TV (`nabaa`) | 3 | timed out |
| UNews (`unews`) | 1 | HTTP 404 |
| Alhurra (`alhurra`) | 3 | [Errno -2] Name or service not known |
| Al Mashhad (`almashhad`) | 1 | HTTP 400 |
| MBC 1 (`mbc1`) | 5 | HTTP 403 |
| MBC Drama (`mbc-drama`) | 4 | HTTP 403 |
| MBC 4 (`mbc4`) | 3 | HTTP 403 |
| MBC 5 (`mbc5`) | 3 | HTTP 403 |
| MBC Max (`mbc-max`) | 1 | HTTP 403 |
| MBC Iraq (`mbc-iraq`) | 3 | HTTP 403 |
| Bab Al Hara (`bab-al-hara`) | 1 | HTTP 403 |
| Maraya (`maraya`) | 1 | HTTP 403 |
| Aflam (`aflam`) | 1 | HTTP 403 |
| Fairuz (`fairuz`) | 1 | HTTP 403 |
| Arabica TV (`arabica`) | 1 | HTTP 500 |
| Rotana Khalijia (`rotana-khalijia`) | 1 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Tarab (`tarab`) | 1 | HTTP 403 |
| MBC Mood (`mbc-mood`) | 1 | HTTP 403 |
| Nogoum FM TV (`nogoum`) | 1 | HTTP 403 |
| Marina TV (`marina`) | 1 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Spacetoon (`spacetoon`) | 3 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Majid (`majid`) | 2 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Baraem (`baraem`) | 1 | HTTP 403 |
| Jeem TV (`jeem`) | 1 | HTTP 403 |
| Abu Dhabi Sport 1 (`ad-sport1`) | 2 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Abu Dhabi Sport 2 (`ad-sport2`) | 2 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Sharjah Sport (`sharjah-sp`) | 3 | HTTP 403 |
| Alkass One (`alkass1`) | 1 | HTTP 403 |
| Alkass Two (`alkass2`) | 1 | HTTP 403 |
| KTV Sport (`ktv-sport`) | 1 | HTTP 403 |
| KTV Sport Plus (`ktv-sport-plus`) | 1 | HTTP 403 |
| Oman Sports (`oman-sports`) | 1 | not an HLS playlist |
| MBC Masr 2 (`mbc-masr2`) | 2 | HTTP 403 |
| MBC Masr Drama (`mbc-masr-drama`) | 1 | HTTP 403 |
| Al Masriyah (`al-masriyah`) | 1 | HTTP 404 |
| Al Nahar (`alnahar`) | 1 | [Errno -3] Temporary failure in name resolution |
| Al Nahar Drama (`alnahar-drama`) | 1 | [Errno -3] Temporary failure in name resolution |
| Abu Dhabi TV (`ad-aloula`) | 2 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Emirates Channel (`emirates`) | 2 | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error |
| Dubai TV (`dubai-tv`) | 1 | HTTP 404 |
| Ajman TV (`ajman-tv`) | 1 | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:  |
| Alrai TV (`alrai`) | 1 | HTTP 403 |
| Al Saudiya Alaan (`saudi-alaan`) | 2 | HTTP 403 |
| SBC (`sbc`) | 2 | HTTP 403 |
| Saudi Thaqafiya (`thaqafiya`) | 1 | HTTP 403 |
| Roya TV (`roya`) | 2 | not an HLS playlist |
| Al Sumaria (`alsumaria`) | 2 | [Errno -2] Name or service not known |
| UTV (`utv`) | 1 | HTTP 403 |
| Al Souriya (`al-souriya`) | 2 | HTTP 403 |
| Orient News (`orient-news`) | 2 | [Errno -2] Name or service not known |
| Al Jazeera Documentary (`ajd`) | 5 | HTTP 404 |
| Asharq Documentary (`asharq-doc`) | 2 | segment: HTTP 404 |
| Nour El Shabeb (`nour-el-shabeb`) | 1 | not an HLS playlist |
| Nour Mariam (`nour-mariam`) | 1 | not an HLS playlist |

## Per-channel detail

| Channel | Verified | Kept | Best | New | Sources |
|---|---|---|---|---|---|
| `aljadeed` | 2 | 4 | ✅ plays everywhere · 540p | 0 | ✅ 📺 ❌ ❌ |
| `lbc` | 1 | 3 | 📺 TV app only (http) · 1080p | 0 | 📺 ❌ ❌ |
| `mtv-lb` | 1 | 3 | ✅ plays everywhere · 540p | 0 | ✅ ❌ ❌ |
| `otv-lb` | 0 | 2 | ⚠️ no CORS · 1080p | 0 | ⚠️ ❌ |
| `nbn` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `teleliban` | 0 | 2 | ❌ no answer · 720p | 0 | ❌ ❌ |
| `lbc-sat` | 2 | 2 | ✅ plays everywhere · 540p | 0 | ✅ 📺 |
| `mayadeen` | 0 | 3 | ❌ no answer · 576p | 0 | ❌ ❌ ❌ |
| `manar` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `vdl` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `red-tv` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `lana-tv` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `al-ittihad` | 1 | 2 | 📺 TV app only (http) · 576p | 0 | 📺 ❌ |
| `nabaa` | 0 | 3 | ❌ no answer · 720p | 0 | ❌ ❌ ❌ |
| `unews` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `alwifak` | 1 | 1 | 📺 TV app only (http) · 432p | 0 | 📺 |
| `aliman` | 1 | 1 | ✅ plays everywhere · 256p | 0 | ✅ |
| `assirat` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `aljazeera` | 5 | 5 | ✅ plays everywhere · 1080p | 2 | ✅ ✅ ✅ ✅ ✅ |
| `ajm` | 4 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ ❌ |
| `alarabiya` | 3 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ❌ ❌ |
| `al-hadath` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ |
| `sky-news-ar` | 3 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ |
| `asharq-news` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ |
| `alaraby` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `alaraby2` | 3 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ |
| `bbc-arabic` | 3 | 3 | ✅ plays everywhere · 720p | 0 | ✅ ✅ ✅ |
| `france24` | 5 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ ✅ |
| `dw-ar` | 4 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ✅ |
| `trt-ar` | 1 | 2 | ✅ plays everywhere · 1440p | 0 | ✅ ❌ |
| `rt-arabic` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `cgtn-arabic` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `alhurra` | 0 | 3 | ❌ no answer | 0 | ❌ ❌ ❌ |
| `alarabiya-b` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `cnbc-arabiya` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `almamlaka` | 1 | 3 | 📺 TV app only (http) · 720p | 0 | 📺 ❌ ❌ |
| `almashhad` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `al-ghad` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `al-qahera-news` | 1 | 1 | 📺 TV app only (http) · 1080p | 0 | 📺 |
| `alhiwar` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `aje` | 5 | 6 | ✅ plays everywhere · 1080p | 2 | ✅ ✅ ✅ ✅ ✅ ❌ |
| `mbc1` | 0 | 5 | ❌ no answer · 1080p | 0 | ❌ ❌ ❌ ❌ ❌ |
| `mbc-drama` | 0 | 4 | ❌ no answer · 1080p | 0 | ❌ ❌ ❌ ❌ |
| `mbc4` | 0 | 3 | ❌ no answer · 1080p | 0 | ❌ ❌ ❌ |
| `mbc5` | 0 | 3 | ❌ no answer · 1080p | 0 | ❌ ❌ ❌ |
| `mbc2` | 1 | 1 | 📺 TV app only (http) · 576p | 0 | 📺 |
| `mbc-action` | 2 | 2 | 📺 TV app only (http) · 1080p | 0 | 📺 📺 |
| `mbc-max` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `mbc-iraq` | 0 | 3 | ❌ no answer · 1080p | 0 | ❌ ❌ ❌ |
| `bab-al-hara` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `maraya` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `aflam` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `rotana-cinema` | 1 | 1 | ✅ plays everywhere · 540p | 0 | ✅ |
| `rotana-classic` | 1 | 2 | ✅ plays everywhere · 540p | 0 | ✅ ❌ |
| `zee-alwan` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `ifilm-ar` | 1 | 3 | ✅ plays everywhere | 0 | ✅ ❌ ❌ |
| `fairuz` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `aghani` | 1 | 1 | ✅ plays everywhere · 1084p | 0 | ✅ |
| `arabica` | 0 | 1 | ❌ no answer · 720p | 0 | ❌ |
| `one-tv` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `mfm` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `onefm` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `senses` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `rotana-clip` | 1 | 1 | ✅ plays everywhere · 540p | 0 | ✅ |
| `rotana-music` | 1 | 1 | ✅ plays everywhere · 540p | 0 | ✅ |
| `rotana-khalijia` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `tarab` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `mbc-mood` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `mazzika` | 1 | 1 | 📺 TV app only (http) · 576p | 0 | 📺 |
| `nogoum` | 0 | 1 | ❌ no answer · 672p | 0 | ❌ |
| `marina` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `falastini` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `spacetoon` | 0 | 3 | ❌ no answer | 0 | ❌ ❌ ❌ |
| `mbc3` | 1 | 2 | 📺 TV app only (http) · 576p | 0 | 📺 ❌ |
| `majid` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `baraem` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `jeem` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `cn-arabic` | 1 | 1 | 📺 TV app only (http) | 0 | 📺 |
| `taha` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `atfal` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `ad-sport1` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `ad-sport2` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `sharjah-sp` | 0 | 3 | ❌ no answer | 0 | ❌ ❌ ❌ |
| `ksa-sports1` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `ksa-sports2` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `alkass1` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `alkass2` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `iraqia-sport` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `ktv-sport` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `ktv-sport-plus` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `bahrain-sports1` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `oman-sports` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `jordan-sport` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `mbc-masr` | 1 | 3 | ✅ plays everywhere · 540p | 0 | ✅ ❌ ❌ |
| `mbc-masr2` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `mbc-masr-drama` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `cbc-egy` | 1 | 3 | 📺 TV app only (http) · 1080p | 0 | 📺 ❌ ❌ |
| `cbc-drama` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `cbc-sofra` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `dmc` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `dmc-drama` | 1 | 1 | 📺 TV app only (http) · 720p | 0 | 📺 |
| `al-masriyah` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `alnahar` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `alnahar-drama` | 0 | 1 | ❌ no answer | 0 | ❌ |
| `ad-aloula` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `emirates` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `dubai-tv` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `sharjah-tv` | 1 | 3 | ✅ plays everywhere · 192p | 0 | ✅ ❌ ❌ |
| `ajman-tv` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `qatar-tv` | 2 | 4 | ✅ plays everywhere · 1008p | 0 | ✅ ✅ ❌ ❌ |
| `qatar-tv2` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `al-rayyan` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `kuwait-tv` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ |
| `alrai` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `bahrain-tv` | 2 | 2 | ✅ plays everywhere · 720p | 0 | ✅ 📺 |
| `oman-tv` | 1 | 3 | ✅ plays everywhere · 360p | 0 | ✅ ❌ ❌ |
| `saudi-tv` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `al-ekhbariya` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `saudi-alaan` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `sbc` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `thikrayat` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `thaqafiya` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `roya` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `jordan-tv` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `amman-tv` | 3 | 3 | ✅ plays everywhere · 720p | 0 | ✅ ✅ 📺 |
| `jordan-drama` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `jordan-comedy` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `al-iraqiya` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `al-iraqia-news` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `alsharqiya` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `alsharqiya-news` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `alsumaria` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `dijlah` | 1 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ |
| `utv` | 0 | 1 | ❌ no answer · 1080p | 0 | ❌ |
| `inews` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `al-rasheed` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `rudaw` | 2 | 4 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ ❌ |
| `kurdistan24` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `palestine-tv` | 1 | 1 | ✅ plays everywhere · 360p | 0 | ✅ |
| `watan-tv` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `maan` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `palestine-alyawm` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `palestine-today` | 1 | 1 | ✅ plays everywhere · 720p | 0 | ✅ |
| `ajyal` | 2 | 2 | 📺 TV app only (http) · 720p | 0 | 📺 📺 |
| `al-najah` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `syria-tv` | 3 | 5 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ✅ ❌ ❌ |
| `syria-al-ikhbariya` | 1 | 1 | 📺 TV app only (http) · 1080p | 0 | 📺 |
| `al-souriya` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `althania` | 1 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ❌ ❌ |
| `halab-today` | 2 | 2 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ |
| `orient-news` | 0 | 2 | ❌ no answer | 0 | ❌ ❌ |
| `ajd` | 0 | 5 | ❌ no answer | 0 | ❌ ❌ ❌ ❌ ❌ |
| `asharq-doc` | 0 | 2 | ❌ no answer · 1080p | 0 | ❌ ❌ |
| `asharq-discovery` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `alarabiya-programs` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `quran-kareem` | 4 | 6 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ 📺 📺 ❌ ❌ |
| `sunna-tv` | 3 | 5 | ✅ plays everywhere · 384p | 0 | ✅ 📺 📺 ❌ ❌ |
| `makkah` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `iqraa` | 2 | 3 | ✅ plays everywhere · 1080p | 0 | ✅ ✅ ❌ |
| `noursat` | 1 | 1 | ✅ plays everywhere · 576p | 0 | ✅ |
| `nour-al-sharq` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `nour-al-koddass` | 1 | 1 | ✅ plays everywhere · 1080p | 0 | ✅ |
| `nour-el-shabeb` | 0 | 1 | ❌ no answer · 720p | 0 | ❌ |
| `nour-mariam` | 0 | 1 | ❌ no answer · 576p | 0 | ❌ |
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
- ⚠️ no CORS — the server answers but browsers will refuse it (only native players such as iPhone Safari)
- ❌ no answer — kept as a last resort; may be geo-blocked for the GitHub runner yet fine at home

Sources are tried by the app in the order listed. The app also remembers which source last worked on each device and starts there.
