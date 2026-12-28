# 如是我聞

[開啟讀誦 App](https://roger9677gmail.github.io/rushi-wowen/)

繁體中文佛經讀誦 PWA。用 iPhone 相機掃描下圖，或在 Safari 開啟上方連結。

![如是我聞安裝網址](assets/iphone.png)

## 加入 iPhone 主畫面

1. 在 Safari 點「分享」，選「加入主畫面」。如果找不到，請先展開「檢視更多內容」。
2. 如有「打開為網頁 App」選項，請開啟後點「加入」。
3. 首次從主畫面啟動時保持連線。打開「設定」中的「加入 iPhone 主畫面」，看到「經文已儲存，可離線閱讀」後即可離線使用。

詳細步驟見 [Apple 使用手冊](https://support.apple.com/zh-tw/guide/iphone/iphea86e5236/ios)。裝置若清除網站資料，須重新連線下載。

## 更新 App

連上網路後，在經藏或讀誦畫面點右上角齒輪，再點「檢查更新」。有新版時會下載程式和離線經文，完成後自動重新開啟，保留這部裝置上的讀誦進度、設定、收藏和自訂經文。下載途中若關閉設定，可以稍後再點「套用更新」。下載失敗時可繼續使用原版。

此按鈕從 v1.2.0 開始提供。舊版使用者請先連網開啟 App，等待下載後完全關閉再重開。請保留網站資料，以免遺失讀誦紀錄和自訂經文。

## 讀誦方式

- 點首頁「開始讀誦」或「繼續讀誦」會自動捲動。點經名可先閱讀，再選「自動捲動」。
- 輕點經文可暫停或繼續，手動滑動會暫停。以滑桿或加減按鈕在 0.2 至 4 倍速間調整。1 倍速按每分鐘約 180 字估算，分段與字級會影響實際速度。
- 點目錄或進度條旁的篇名可跳至各分或段落。《普賢行願品》可以直接跳至十大願、受持功德或偈頌。《地藏菩薩本願經》分上、中、下三卷，共十三品。點右下的展開圖示進入專注模式，右上可返回。離開 App 或切到背景時會暫停。
- 閱讀設定可調字體、字級、行距及配色。開啟自動接續可依經集順序讀下一部。保持螢幕常亮須瀏覽器支援，低耗電模式可能會限制此功能。
- 在六部內建經文的閱讀頁點右上角「注音」即可顯示或隱藏每個字右側的直排注音。也可以在「閱讀設定」裡切換並預覽。初次使用預設關閉，之後會記住選擇，離線同樣可用。自行新增的經文不會自動標音。
- 讀誦時由使用者自行出聲，App 不播放人聲。
- 用「新增經文」貼上內文或匯入 UTF-8 純文字檔。個人新增的經文、收藏、進度及設定僅儲存在目前裝置的瀏覽器中，不會上傳。Safari 與主畫面 App 的儲存空間可能分開，建議先安裝再匯入，並自行保留原稿。

## 經文與美術

依[和裕文化 C098《四合經》](https://iherlu.art/?product=c098)目錄，收錄《金剛般若波羅蜜經》《藥師琉璃光如來本願功德經》《佛說阿彌陀經》《妙法蓮華經觀世音菩薩普門品第二十五》。另在「單行經典」收錄[《普賢行願品》](https://iherlu.art/?product=c321)與[《地藏菩薩本願經》](https://iherlu.art/?product=c021)。

內容採中文維基文庫古譯本，未收錄紙本儀軌及附錄。右側注音參照和裕公開試閱與其他國語課誦資料整理，未逐字核對和裕全書，文字、分段及讀音可能有所不同。

感謝維基文庫貢獻者。經文整理採 CC BY-SA 4.0，底本、校訂及授權詳見[四合經](data/FOUR-SOURCES.md)及[單行經典](data/MORE-SOURCES.md)。內嵌字型取自 [Noto Serif TC](assets/OFL.txt) 及 [Noto Serif CJK TC](assets/extra-OFL.txt)，均採 SIL OFL 1.1。首頁山水與經書圖案為本專案以 OpenAI 圖像工具生成的插畫。

介面參考[受持讀誦](https://apps.apple.com/tw/app/id6804532326)的收藏、進度記憶與閱讀設定，為獨立製作的應用。

## 本機開發和發佈

靜態 HTML、CSS 和 JavaScript 可直接部署至 HTTPS 站點。從專案目錄執行 `python -m http.server 8000 --bind 127.0.0.1`，然後開啟 `http://127.0.0.1:8000/`。從檔案總管直接開啟 HTML 可預覽，離線安裝須使用 HTTPS 或 localhost。

- 發佈使用 GitHub Pages 的 main 分支根目錄。每次更新內容時，請將 `app.js` 和 `sw.js` 的 `APP_VERSION` 同步升版，並在 `sw.js` 更新離線預載清單。
- 經文重建方法見[四合經來源](data/FOUR-SOURCES.md)及[單行經典來源](data/MORE-SOURCES.md)。如要重建字型子集，請將 [Noto Serif TC 可變字型](https://github.com/google/fonts/tree/main/ofl/notoseriftc) 存成 `work/NotoSerifTC.ttf`，安裝 `fonttools[woff]` 後執行 `python tools/font.py`。
- 經文有變動時，請安裝 `pypinyin==0.55.0` 並執行 `python tools/build_zhuyin.py` 重建注音，核對讀音後一併提交 `data/zhuyin.js`。
- 安裝 Python Playwright 及 Chromium、WebKit，執行 `python tools/check_reader.py --browser both` 以檢查手機版、離線重載、讀誦速度與進度恢復。
- 執行 `python tools/check_updates.py --browser both` 模擬版本更新、離線和不完整的發佈，確認資料保留及離線可用性。
