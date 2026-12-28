# 《四合經》經文來源

本應用依[和裕文化《四合經》C098 的目錄](https://iherlu.art/?product=c098)安排四篇經文。讀誦內容取自下列中文維基文庫的繁體版本。紙本的版面、儀軌及附錄未收錄，文字、分段和標點可能與手邊版本有異。

| 篇目與維基文庫固定版本 | 古譯及整理說明 | 正文漢字數 |
| --- | --- | ---: |
| [金剛般若波羅蜜經](https://zh.wikisource.org/w/index.php?oldid=14228925&variant=zh-hant) | 鳩摩羅什譯，依維基文庫所載江味農校定本。保留三十二分及偈頌，移除分題解說。 | 5,178 |
| [藥師琉璃光如來本願功德經](https://zh.wikisource.org/w/index.php?oldid=14225026&variant=zh-hant) | 玄奘譯，採含藥師咒的流通本。補三處引號，依《大正藏》將「蚊虻等佈」校為「蚊虻等怖」、「長病贏瘦」校為「長病羸瘦」。 | 5,389 |
| [佛說阿彌陀經](https://zh.wikisource.org/w/index.php?oldid=2665411&variant=zh-hant) | 鳩摩羅什譯，依《大正藏》將「衹樹」校為「祇樹」。經末另附的往生咒及解說未收錄。 | 1,859 |
| [妙法蓮華經觀世音菩薩普門品第二十五](https://zh.wikisource.org/w/index.php?oldid=2646614&variant=zh-hant) | 鳩摩羅什譯《妙法蓮華經》第二十五品，保留重頌，每四句分一段。 | 2,062 |

四篇僅計正文漢字，標題與標點不計。已依 [CBETA 漢文大藏經](https://github.com/cbeta-org/xml-p5/tree/master/T) T0235、T0450、T0366 及 T0262 第二十五品比對起訖及主要段落。不同底本的異文原則上保留。

## 國語注音

注音共 14,831 字，包括經名、譯者、分題及正文。漢字右側由上到下排注音，聲調靠右，一聲不標。參考[和裕《四合經》公開試閱](https://a1.wisdomchild.art/books/wzbo/)及下列單行本可見的字音，並依上下文區分多音字及「一」「不」的變調。和裕公開試閱僅涵蓋部分頁面，未逐字核對紙本全文，專名及咒語依不同傳承可有異讀。

- [金剛經三十二分](https://a1.wisdomchild.art/books/buuh/)及《四合經》經首。可見「般若」「給孤獨園」「白佛言」「降伏」「願樂欲聞」等，並參考[三十二分逐字注音對照](https://sutramoments.com/sutras/diamond-sutra)。
- [藥師經](https://a1.wisdomchild.art/books/dfxl/)經首的「薄伽梵」「樂音樹」等。咒語與專名詳見[藥師經校讀說明](../tools/medicine-notes.md)。
- [佛說阿彌陀經](https://a1.wisdomchild.art/books/fnit/)與[普門品](https://a1.wisdomchild.art/books/cjva/)試閱。另參考靈鷲山國語注音本，詳見[專名及異讀說明](../tools/names-notes.md)。

以 [pypinyin 0.55.0](https://github.com/mozillazg/python-pinyin) 產生單字初讀，加入本專案的詞音表與語境規則後預先產製離線注音檔。[pypinyin 授權](pypinyin-LICENSE.txt)

## 署名及授權

古譯原典屬公有領域。感謝中文維基文庫各頁歷史所列貢獻者與 CBETA 中華電子佛典協會。四篇經文經本專案整理段落、移除空白及網頁註記，並作表中所列校訂。經文整理部分依[創用 CC 姓名標示－相同方式分享 4.0 國際授權條款（CC BY-SA 4.0）](https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hant)提供。轉載請保留來源、譯者、授權和修改說明。

## 重建資料

應用已內附 `data/four.js`，日常閱讀不需連線。若要重建，請先安裝 Python 3.10 以上及 `beautifulsoup4`、`requests`，連線執行 `python tools/build_four.py`。腳本會檢查經首、經尾、字數、三十二分、十二大願、藥師咒、六方諸佛及普門品偈頌。
