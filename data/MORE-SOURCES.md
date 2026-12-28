# 《普賢行願品》及《地藏經》讀誦底本

篇名、譯者及卷次參照和裕文化的書目和試閱。正文採中文維基文庫繁體古譯本，字形、標點、分段與紙本容有差異。紙本所附的儀軌、注音及版面未轉錄。

## 《大方廣佛華嚴經普賢行願品》

唐罽賓國三藏般若奉詔譯。對應[和裕 C321 書目](https://iherlu.art/?product=c321)及[試閱](https://a1.wisdomchild.art/books/czsq/)。讀誦正文為《四十華嚴》卷第四十〈入不思議解脫境界普賢行願品〉，取自[中文維基文庫固定版本 843429](https://zh.wikisource.org/w/index.php?oldid=843429&variant=zh-hant)。含十大行願、六十二首四句偈及末段，共 5,479 個正文漢字。

為方便尋找段落，編輯在正文之外新增 14 個導覽標題。十大願依經首列舉的願名標示，例如第四願標為「懺悔業障」，後文解說保留底本的「言懺除業障者」。導覽標題不參與讀誦。

## 《地藏菩薩本願經》

唐于闐國三藏沙門實叉難陀譯。卷次依[和裕 C021 試閱](https://a1.wisdomchild.art/books/oowx/)及[書店所載目錄](https://www.ncc.com.tw/books/goods.php?id=14804)。三卷十三品共 16,948 個正文漢字，從〈忉利天宮神通品第一〉起，至〈囑累人天品第十三〉止。

| 中文維基文庫固定版本 | 篇目 | 正文漢字 |
| --- | --- | ---: |
| [上卷 2650308](https://zh.wikisource.org/w/index.php?oldid=2650308&variant=zh-hant) | 第一至四品 | 5,862 |
| [中卷 13955796](https://zh.wikisource.org/w/index.php?oldid=13955796&variant=zh-hant) | 第五至九品 | 6,167 |
| [下卷 7911942](https://zh.wikisource.org/w/index.php?oldid=7911942&variant=zh-hant) | 第十至十三品 | 4,919 |

第一品去除「一作『克』」及「一作『說』」兩則異文小註。參照《大正藏》校訂第一品「摩西首羅天」為「摩醯首羅天」、第三品「八萬余里」為「八萬餘里」、第八品「土地靈祁」為「土地靈祇」、第十品三處「不可為諭」為「不可為喻」。其餘異文依所用底本。

## 注音

右側注音依和裕兩書公開試閱中可見的字音與排法整理。用 [pypinyin 0.55.0](https://github.com/mozillazg/python-pinyin) 產生初讀，搭配詞音表、語境和變調規則。佛名、譯名及多音字另參考靈鷲山注音本與教育部辭典。可核對的試閱頁數有限，未逐字核對和裕全書。詳見[注音校讀紀錄](../tools/more-notes.md)及 [pypinyin 授權](pypinyin-LICENSE.txt)。

## 整理、署名及授權

兩篇均已透過 [CBETA 漢文大藏經](https://github.com/cbeta-org/xml-p5/tree/master/T) T0293 卷第四十及 T0412 比對正文。字數僅計正文漢字，不含標題、標點和導覽。已移除空白及網頁註記，部分長段落按句讀拆分，偈頌每四句分為一段，末段不足四句則按原文保留。

古譯原典屬公有領域。感謝中文維基文庫各頁歷史所列貢獻者與 CBETA 中華電子佛典協會。經文整理部分依[創用 CC 姓名標示－相同方式分享 4.0 國際授權條款（CC BY-SA 4.0）](https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hant)提供。轉載請保留來源、譯者、授權及修改說明。

離線讀誦使用 `data/more.js`。若要重建，請使用 Python 3.10 以上、`beautifulsoup4` 與 `requests`，連線執行 `python tools/build_more.py`。腳本共用 `tools/build_four.py` 的下載與去空白函式，會檢查經首經尾、分卷、逐品字數、偈頌與導覽位置。
