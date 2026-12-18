#!/usr/bin/env python3
"""文字数別ページ（chars.html と chars-{N}.html）と sitemap.xml の chars 系URLを生成する。

使い方（リポジトリのルートで実行）:
    python3 scripts/gen_nchars.py

- 換算表の数値（バイト数・原稿用紙換算など）はこのスクリプトで計算して埋め込む。
- テスト用文字列（N-1 / N / N+1）はページ側の JavaScript で生成し、
  その場で数えた文字数・バイト数を表示する（Pythonの計算値と一致するかをテストで確認できる）。
- sitemap.xml は chars 系のURLだけを入れ替え、ほかのURLはそのまま残す（NOINDEX のページは入れない）。
- guide-limits.html の早見表（<!-- LIMITS:START --> 〜 <!-- LIMITS:END -->）を limits_data.py から作り直す。
- AdSense のコードは検索に出すページだけに入れる（NOINDEX のページには入れない）。
"""

import html
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limits_data import CHECKED, LIMITS, SOURCES  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_URL = "https://moji.labfond.com/"

LENGTHS = [100, 120, 140, 160, 255, 256, 280, 400, 500, 1000, 1024,
           2000, 2200, 3000, 4000, 8000, 10000, 32767, 65535]

# 各文字数の解説。仕様値は limits_data.CHECKED の日付に公式資料で確認したもの。
# summary は一覧ページ用の一行説明、notes はページ本文（段落のリスト、HTML可）、
# sources はページ末尾に出す出典（limits_data.SOURCES のキー）。
# NOINDEX に入れたページは、固有の解説が薄いため検索に出さない（noindex・広告なし・sitemap外）。
NOINDEX = {100, 256, 1000, 3000}

INFO = {
    100: {
        "summary": "短い自己PR・アンケートの自由記述・商品の一言説明など",
        "notes": [
            "アンケートの自由記述や、短い自己PR・商品の一言説明などでよく見かける長さです。",
            "400字詰め原稿用紙の4分の1にあたります。",
        ],
        "sources": [],
    },
    120: {
        "summary": "検索結果の説明文（meta description）の目安としてよく挙がる長さ",
        "notes": [
            "Google検索の結果に出る説明文（meta description）は、日本語では「120字前後まで」が目安としてよく挙げられます。ただし Google の公式ドキュメントでは、<b>説明文の長さに上限はなく、検索結果では端末の幅に合わせて必要に応じて省略される</b>とされています。120字は Google が決めた数字ではなく、「省略されにくい長さ」の経験的な目安です。",
            "省略される位置は端末や検索語によって変わるため、大事な言葉は前半に置くのが安全です。",
            "エントリーシートや応募フォームの短い設問でも見かける長さです。",
        ],
        "sources": ["google_snippet"],
    },
    140: {
        "summary": "旧Twitterの上限。今のXでは全角だけなら140字が目安",
        "notes": [
            "旧Twitterの投稿の上限として知られた長さです。",
            "現在のX（旧Twitter）は上限を280とし、日本語などの全角文字を1字=2として数えます。そのため、<b>全角だけの文章なら140字が上限の目安</b>になります（半角英数字は1字=1、URLは長さにかかわらず23として数えます）。",
            "Xの公式ドキュメントでは、絵文字は肌の色の違いや家族の組み合わせ（👨‍👩‍👧 など、複数の文字をつないだもの）でも<b>1つ2</b>と数え、文字は Unicode の正規化（NFC）をしてから数えるとされています。そのため、見た目の文字数・JavaScript の length・Xの数え方は、それぞれ違う値になることがあります。",
        ],
        "sources": ["x"],
    },
    160: {
        "summary": "SMS 1通の長さ（半角英数字のみの場合）",
        "notes": [
            "SMS（ショートメッセージ）の1通は、半角英数字だけなら<b>160字</b>、日本語を含むと<b>70字</b>です。1通に入るデータ量は同じで、半角英数字は1字7ビット（160字×7ビット＝1,120ビット）、日本語を含むときは1字2バイト（70字×2バイト＝140バイト＝1,120ビット）で送るため、字数が変わります。",
            "それより長いSMSは、複数の通をつなげて送ります。つなぐための情報を各通に入れる分、1通に入る字数は全角67字・半角153字に減ります。ドコモの「最大670字（半角英数字のみなら1,530字）」は、67字×10通・153字×10通にあたります（ドコモの説明では、71〜670字のSMSは1回の送信で2〜10通分になります）。",
            "古い機種などでは全角70字までしか入力できない場合があるため、相手の環境が分からない連絡では70字以内に収めると確実です。",
        ],
        "sources": ["docomo_sms"],
    },
    255: {
        "summary": "VARCHAR(255)・ファイル名の上限など、1バイトで表せる最大値",
        "notes": [
            "255は1バイト（8ビット）で表せる最大の数（2<sup>8</sup>−1）で、システムの上限によく使われます。",
            "<b>データベースの VARCHAR(255)</b>：MySQL の VARCHAR(M) の M は<b>文字数</b>です。値の長さを記録する領域は、値が255バイト以下なら1バイト、それを超えうる列では2バイトになります。utf8mb4 では1文字が最大4バイトなので、VARCHAR(255) は最大1,020バイトになり、長さの記録には2バイト使われます。",
            "<b>ファイル名の上限</b>：Linux の ext4 ではファイル名は255<b>バイト</b>までなので、UTF-8の日本語（1字3バイト）だと85字が上限です。Windows（NTFS）では、パスの1要素（ファイル名やフォルダ名）が255文字（UTF-16の単位）までです。",
        ],
        "test_note": "VARCHAR(255) の列や、255字上限の入力欄の境界値テストには、254・255・256字の文字列を使います。全角の「あ」を使うと、文字数の上限とバイト数の上限のどちらで判定しているかも確かめられます。",
        "sources": ["mysql_string", "mysql_storage", "ext4", "ntfs"],
    },
    256: {
        "summary": "2の8乗。255との境界（1つずれ）のテストに",
        "notes": [
            "256は2<sup>8</sup>で、メモリやバッファの大きさとしてよく使われる数です。",
            "<b>VARCHAR(255) との境界</b>：VARCHAR(255) の列に256字を入れようとすると、MySQL の strict モード（既定で有効）ではエラーになり、strict モードでない場合は255字に切り詰められて警告が出ます。上限ちょうど（255）と1つ超え（256）の両方を試すのが、境界値テストの基本です。",
            "上限を「255」と「256」のどちらで実装しているかは、仕様書と実装でずれやすいポイントです。",
        ],
        "sources": ["mysql_sqlmode"],
    },
    280: {
        "summary": "X（旧Twitter）の投稿の上限",
        "notes": [
            "X（旧Twitter）の通常の投稿の上限は280です。ただし、日本語などの全角文字・絵文字は1字=2、URLは長さにかかわらず23として数えます。",
            "たとえば「日本語100字＋URL1つ」なら100×2＋23＝223、「半角英数字200字＋絵文字3つ」なら200＋3×2＝206です。半角英数字だけなら280字、全角だけなら140字が上限の目安になります。",
            "有料プランでは長い投稿ができる場合があります。",
        ],
        "sources": ["x"],
    },
    400: {
        "summary": "原稿用紙1枚分。エントリーシートの定番",
        "notes": [
            "400字詰め原稿用紙1枚分です（20字×20行）。",
            "エントリーシートの志望動機・自己PRや、小論文の課題などでよく指定される長さです。「400字以内」と指定されたときは、8〜9割以上（320〜360字程度）を目安にする、という考え方がよく紹介されます。",
            "原稿用紙に手で書く場合は、段落の初めの1マスや、改行したあとの行末の空きマスも用紙を使います。そのため、文字数が400字以下でも、段落が多いと1枚に収まらないことがあります。",
        ],
        "sources": [],
    },
    500: {
        "summary": "Threadsの投稿上限、LINE公式アカウントの吹き出し1つ分など",
        "notes": [
            "<b>Threads</b> の投稿の上限は500です。Threads API のドキュメントでは、<b>絵文字は UTF-8 のバイト数で数える</b>とされています。たとえば 😀 は UTF-8 で4バイトなので、この数え方では1つで4を使います。絵文字の多い投稿は、見た目の字数より早く上限に届くことがあります。",
            "<b>LINE公式アカウント</b>のテキストメッセージは、吹き出し1つに500字まで入れられます。",
            "原稿用紙1枚と4分の1にあたります。",
        ],
        "sources": ["threads_api", "line"],
    },
    1000: {
        "summary": "原稿用紙2.5枚分。レポート・小論文の目安",
        "notes": [
            "400字詰め原稿用紙2.5枚分です。",
            "大学のレポートや小論文、ブログの短めの記事などでよく指定される長さです。",
        ],
        "sources": [],
    },
    1024: {
        "summary": "2の10乗。半角なら1KiB",
        "notes": [
            "1024は2<sup>10</sup>で、1KiB（キビバイト）のバイト数です。",
            "半角英数字1024字はUTF-8で1,024バイト（1KiB）ですが、全角1024字は3,072バイト（3KiB）になります。「1KBまで」のような上限が文字数なのかバイト数なのかで、入る日本語の量が3倍違う点に注意が必要です。",
        ],
        "sources": [],
    },
    2000: {
        "summary": "Discordのメッセージ上限。原稿用紙5枚分",
        "notes": [
            "Discord の1メッセージの上限は2,000字です（有料プランの Nitro では4,000字。Nitro Basic は2,000字のまま）。",
            "400字詰め原稿用紙5枚分にあたります。",
        ],
        "sources": ["discord"],
    },
    2200: {
        "summary": "Instagramのキャプションの上限",
        "notes": [
            "Instagram の投稿のキャプション（本文）の上限は2,200字です。",
            "Instagram API のドキュメントでは、キャプションは「最大2,200字・ハッシュタグ30個・@タグ20個」とされています。ハッシュタグや @メンションもキャプションの一部なので、2,200字に含まれます。",
        ],
        "sources": ["instagram"],
    },
    3000: {
        "summary": "LinkedInの投稿上限。SEO記事の目安としてもよく挙がる長さ",
        "notes": [
            "LinkedIn の通常の投稿の上限は3,000字です。",
            "SEO記事の本文の目安として「3,000字」が挙げられることもありますが、検索順位と文字数に決まった関係があるわけではありません。",
            "原稿用紙7.5枚分にあたります。",
        ],
        "sources": ["linkedin"],
    },
    4000: {
        "summary": "Oracle の VARCHAR2 の上限（4,000バイト）",
        "notes": [
            "<b>Oracle Database の VARCHAR2</b> は、標準設定（MAX_STRING_SIZE = STANDARD）では最大<b>4,000バイト</b>です（EXTENDED にすると32,767バイト）。",
            "長さの単位は既定ではバイト（NLS_LENGTH_SEMANTICS = BYTE）なので、文字コードが AL32UTF8 のデータベースでは、全角（1字3バイト）だと<b>約1,333字</b>しか入りません。VARCHAR2(4000 CHAR) と文字数で指定しても、4,000バイトの上限は変わりません。",
            "このほか、Discord の有料プラン（Nitro）のメッセージ上限も4,000字です。",
        ],
        "test_note": "VARCHAR2(4000) の列のテストでは、半角3,999・4,000・4,001字に加えて、全角（3バイト文字）で4,000バイトを超える長さ（全角1,334字以上）も試しておくと、バイト数の上限による切り捨てやエラーを確認できます。",
        "sources": ["oracle_limits", "oracle_mss", "discord"],
    },
    8000: {
        "summary": "SQL Server の varchar(n) の上限（8,000バイト）",
        "notes": [
            "<b>SQL Server の varchar(n)・char(n)</b> は、n に指定できる最大値が<b>8,000</b>で、n は<b>バイト数</b>です。これを超える長さを入れたい場合は varchar(max) を使います。",
            "日本語を扱うことの多い <b>nvarchar(n)</b> は、n の最大値が<b>4,000</b>（2バイト単位）です。サロゲートペア文字（𠮷や絵文字）は1字で2単位を使います。",
            "SQL Server 2019以降のUTF-8照合順序を使う varchar では、全角（1字3バイト）だと約2,666字までになります。",
        ],
        "test_note": "varchar(8000) / nvarchar(4000) の列のテストでは、上限ちょうどと1つ超えに加えて、全角文字やサロゲートペア文字を含む文字列で、バイト数（または2バイト単位）の上限で切られないかを確認します。",
        "sources": ["mssql_varchar", "mssql_nvarchar"],
    },
    10000: {
        "summary": "Threadsの添付テキストの上限。長文入力のテストに",
        "notes": [
            "<b>Threads</b> では2025年9月から、投稿に最大<b>10,000字</b>の長文テキストを添付できるようになりました（投稿本文そのものの上限は500のまま）。",
            "400字詰め原稿用紙25枚分です。入力欄に長い文章を貼り付けたときの表示崩れや動作の重さ、保存できるかどうかを確認する長文テストにもよく使われる長さです。",
        ],
        "sources": ["threads_attach"],
    },
    32767: {
        "summary": "Excel の1セルに入る最大文字数",
        "notes": [
            "<b>Excel の1つのセルに入る文字数の上限は32,767字</b>です（2<sup>15</sup>−1）。同じ仕様表では、1セル内の改行は253個までとされています。長い文章をセルに貼るときは、文字数と改行の数の両方に上限があります。",
            "Oracle Database の VARCHAR2 を拡張設定（MAX_STRING_SIZE = EXTENDED）にしたときの上限も32,767バイトです。",
        ],
        "sources": ["excel", "oracle_limits"],
    },
    65535: {
        "summary": "MySQL の TEXT 型の上限（65,535バイト）",
        "notes": [
            "65535は2<sup>16</sup>−1で、2バイトで表せる最大の数です。",
            "<b>MySQL の TEXT 型</b>は最大<b>65,535バイト</b>です。上限は文字数ではなくバイト数なので、utf8mb4 で全角（1字3バイト）だと<b>約21,845字</b>、絵文字など4バイト文字だけなら16,383字までしか入りません。これより長いデータには MEDIUMTEXT（約16MB）や LONGTEXT（約4GB）を使います。",
            "また MySQL では、1行に含められる列の合計サイズも65,535バイトまでという制限があります（TEXT・BLOB 型の列は、中身ではなく数バイト分だけが数えられます）。",
        ],
        "test_note": "TEXT 型の列のテストでは、半角65,535字（=65,535バイト）がちょうど入るか、全角で65,535バイトを超える長さ（全角21,846字以上）がエラーや切り捨てになるかを確認します。",
        "sources": ["mysql_storage", "mysql_string"],
    },
}

HEAD_COMMON = """<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-V8JH33MYT1"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', 'G-V8JH33MYT1');
  gtag('config', 'G-GK0SS0BLJ9');
</script>"""

ADSENSE = """<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8669900012623128" crossorigin="anonymous"></script>"""

REDIRECT = """<script>
  if (location.hostname.endsWith("github.io")) {
    var path = location.pathname.replace(/^\\/Tools_produce1/, "");
    location.replace("https://moji.labfond.com" + path + location.search + location.hash);
  }
</script>"""

STYLE = """<style>
  :root {
    --bg: #f6f6f4;
    --panel: #ffffff;
    --border: #dcdcd6;
    --text: #1b2233;
    --text-sub: #555c6b;
    --accent: #23427a;
    --accent-soft: #eceef2;
    --danger: #c0281f;
    --masu: #a9472f;
    --ink-btn: #1b2233;
    --ink-btn-text: #ffffff;
    --radius: 8px;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --bg: #14161b;
      --panel: #1c1f26;
      --border: #343844;
      --text: #e8eaef;
      --text-sub: #a2a8b5;
      --accent: #9db8f0;
      --accent-soft: #262a33;
      --danger: #ff7a70;
      --masu: #d98a70;
      --ink-btn: #e8eaef;
      --ink-btn-text: #14161b;
    }
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "Yu Gothic UI", "Segoe UI", sans-serif;
    padding: env(safe-area-inset-top, 0px) 16px env(safe-area-inset-bottom, 0px);
    display: flex;
    flex-direction: column;
    align-items: center;
  }
  .wrap { width: 100%; max-width: 780px; padding: 24px 0 40px; }
  .site-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px; gap: 8px; }
  .site-brand { font-size: 0.95rem; font-weight: 800; color: var(--text); text-decoration: none; letter-spacing: 0.02em; }
  .site-footer {
    margin-top: 36px; padding-top: 16px; border-top: 1px solid var(--border);
    display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px;
    font-size: 0.75rem; color: var(--text-sub);
  }
  .site-footer nav { display: flex; gap: 14px; flex-wrap: wrap; }
  .site-footer a { color: var(--text-sub); text-decoration: none; }
  .site-footer a:hover { color: var(--accent); }
  .breadcrumb { font-size: 0.75rem; color: var(--text-sub); margin: 0 0 10px; }
  .breadcrumb a { color: var(--text-sub); }
  h1 { font-size: 1.25rem; font-weight: 700; margin: 0 0 4px; }
  .lead { color: var(--text-sub); font-size: 0.85rem; margin: 0 0 24px; }
  .doc-panel { background: var(--panel); border: 1px solid var(--border); border-radius: var(--radius); padding: 24px; }
  .doc-panel + .doc-panel { margin-top: 16px; }
  .doc-panel h2 { font-size: 1.05rem; font-weight: 700; margin: 0 0 12px; color: var(--accent); }
  .doc-panel p, .doc-panel li { font-size: 0.9rem; line-height: 1.85; }
  .doc-panel a { color: var(--accent); }
  .note { font-size: 0.8rem !important; color: var(--text-sub); background: var(--bg); border-radius: 10px; padding: 10px 14px; }
  .tbl-wrap { overflow-x: auto; margin: 10px 0 6px; }
  table { border-collapse: collapse; width: 100%; font-size: 0.86rem; }
  th, td { border-bottom: 1px solid var(--border); padding: 8px 6px; text-align: left; vertical-align: top; }
  th { color: var(--text-sub); font-weight: 700; font-size: 0.78rem; }
  td.num { white-space: nowrap; font-weight: 700; font-variant-numeric: tabular-nums; text-align: right; }
  .ts-item { border: 1px solid var(--border); border-radius: 12px; padding: 10px 12px; margin-bottom: 10px; }
  .ts-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 0.8rem; color: var(--text-sub); }
  .ts-head b { color: var(--text); }
  .ts-preview { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.8rem; margin-top: 6px; overflow-wrap: anywhere; color: var(--text-sub); }
  .copy-btn {
    font-family: inherit; font-size: 0.75rem; font-weight: 600; padding: 5px 12px; border-radius: 6px;
    background: var(--panel); border: 1px solid var(--text-sub); color: var(--text); cursor: pointer; white-space: nowrap;
  }
  .copy-btn:active { opacity: 0.7; }
  .cta { display: inline-block; margin: 6px 8px 4px 0; padding: 10px 18px; border-radius: 6px; background: var(--ink-btn); color: var(--ink-btn-text) !important; text-decoration: none; font-weight: 700; font-size: 0.88rem; }
  .cta.sub { background: transparent; border: 1px solid var(--text-sub); color: var(--text) !important; }
  .len-chips { display: flex; flex-wrap: wrap; gap: 6px; padding: 0; margin: 4px 0 0; list-style: none; }
  .len-chips a { display: inline-block; font-size: 0.8rem; font-weight: 600; padding: 5px 11px; border-radius: 6px; background: var(--bg); border: 1px solid var(--border); text-decoration: none; }
  .len-chips a[aria-current] { background: var(--panel); border-color: var(--masu); color: var(--masu); }
  .card-list { list-style: none; padding: 0; margin: 0; }
  .card-list li { border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
  .card-list a { font-weight: 700; text-decoration: none; }
  .card-list a:hover { text-decoration: underline; }
  .card-list p { margin: 2px 0 0; font-size: 0.84rem; color: var(--text-sub); line-height: 1.7; }
  .src-h { font-size: 0.8rem; color: var(--text-sub); margin: 14px 0 4px; font-weight: 700; }
  .src-list { margin: 0 0 8px; padding-left: 1.2em; }
  .src-list li { font-size: 0.78rem !important; line-height: 1.6 !important; }
  .toast {
    position: fixed; left: 50%; bottom: calc(24px + env(safe-area-inset-bottom, 0px)); transform: translateX(-50%);
    background: var(--text); color: var(--bg); padding: 10px 18px; border-radius: 6px; font-size: 0.85rem; font-weight: 600;
    opacity: 0; pointer-events: none; transition: opacity 0.2s ease; z-index: 10; white-space: nowrap;
  }
  .toast.show { opacity: 1; }
</style>"""

FOOTER = """  <footer class="site-footer">
    <span>© 2026 モジツール</span>
    <nav>
      <a href="usage.html">使い方</a>
      <a href="guide.html">解説記事</a>
      <a href="chars.html">文字数別</a>
      <a href="faq.html">よくある質問</a>
      <a href="about.html">運営者情報</a>
      <a href="https://labfond.com/">labfondのほかのサイト</a>
      <a href="privacy.html">プライバシーポリシー</a>
      <a href="contact.html">お問い合わせ</a>
    </nav>
  </footer>"""

SW = """if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./service-worker.js').catch(() => {});
  });
}"""

# テスト用文字列をページ側で生成・計測するスクリプト。
# 文字数はコードポイント単位（[...s].length）、バイト数は UTF-8（TextEncoder）で数える。
TS_SCRIPT = """(function () {
  const toast = document.getElementById('toast');
  let timer = null;
  function showToast(msg) {
    toast.textContent = msg;
    toast.classList.add('show');
    clearTimeout(timer);
    timer = setTimeout(() => toast.classList.remove('show'), 2000);
  }
  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch (e) {
      const tmp = document.createElement('textarea');
      tmp.value = text;
      tmp.style.position = 'fixed';
      tmp.style.opacity = '0';
      document.body.appendChild(tmp);
      tmp.select();
      document.execCommand('copy');
      document.body.removeChild(tmp);
    }
    showToast('コピーしました');
  }
  const enc = new TextEncoder();
  document.querySelectorAll('.ts-item').forEach(item => {
    const ch = item.dataset.char;
    const len = parseInt(item.dataset.len, 10);
    const str = ch.repeat(len);
    item.querySelector('.ts-chars').textContent = [...str].length.toLocaleString();
    item.querySelector('.ts-bytes').textContent = enc.encode(str).length.toLocaleString();
    const preview = str.length > 40 ? str.slice(0, 40) + '…' : str;
    item.querySelector('.ts-preview').textContent = preview;
    item.querySelector('.copy-btn').addEventListener('click', () => copy(str));
  });
})();"""


def fmt(n):
    if isinstance(n, float):
        if n.is_integer():
            return f"{int(n):,}"
        return f"{n:,.2f}".rstrip("0").rstrip(".")
    return f"{n:,}"


def compute(n):
    """換算表の値。テストからも使う。"""
    return {
        "genko_sheets": n / 400,           # 400字詰め原稿用紙の枚数（小数）
        "genko_ceil": math.ceil(n / 400),  # 必要な枚数（切り上げ）
        "genko_lines": math.ceil(n / 20),  # 20字詰めの行数
        "utf8_half": n,                    # 半角英数字のUTF-8バイト数
        "utf8_full": n * 3,                # 全角かな・漢字のUTF-8バイト数
        "utf8_supp": n * 4,                # 絵文字・𠮷などのUTF-8バイト数
        "sjis_half": n,                    # Shift_JIS 半角
        "sjis_full": n * 2,                # Shift_JIS 全角
        "utf16_bmp": n * 2,                # UTF-16 バイト数（ふつうの文字）
        "utf16_supp": n * 4,               # UTF-16 バイト数（サロゲートペア文字）
        "x_half": n,                       # X の重み付き文字数（半角英数字）
        "x_full": n * 2,                   # X の重み付き文字数（全角）
    }


def page_head(title, desc, canonical, noindex=False):
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<link rel="canonical" href="{canonical}">
{REDIRECT}
{HEAD_COMMON}
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
{ROBOTS_NOINDEX if noindex else ""}<link rel="manifest" href="./manifest.json">
<meta name="theme-color" content="#1b2233">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" href="/favicon-192.png" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
{STYLE}
{"" if noindex else ADSENSE}
</head>
<body>
<div class="wrap">
  <header class="site-header">
    <a class="site-brand" href="index.html">モジツール</a>
  </header>
"""


ROBOTS_NOINDEX = '<meta name="robots" content="noindex, follow">\n'


def sources_html(keys):
    """出典の一覧（確認日つき）。"""
    if not keys:
        return ""
    items = "".join(
        f'<li><a href="{html.escape(SOURCES[k][1])}" rel="noopener" target="_blank">{html.escape(SOURCES[k][0])}</a></li>'
        for k in keys)
    return (f'    <h3 class="src-h">出典（{CHECKED}に確認）</h3>\n'
            f'    <ul class="src-list">{items}</ul>\n')


def len_chips(current=None):
    items = []
    for n in LENGTHS:
        cur = ' aria-current="page"' if n == current else ""
        items.append(f'<li><a href="chars-{n}.html"{cur}>{fmt(n)}字</a></li>')
    return '<ul class="len-chips">' + "".join(items) + "</ul>"


def ts_item(label, ch, length, kind):
    return (
        f'<div class="ts-item" data-char="{ch}" data-len="{length}" data-kind="{kind}">'
        f'<div class="ts-head"><span><b>{label}</b>：<span class="ts-chars">-</span>文字'
        f' ／ <span class="ts-bytes">-</span>バイト(UTF-8)</span>'
        f'<button type="button" class="copy-btn">コピー</button></div>'
        f'<div class="ts-preview"></div></div>'
    )


def build_page(n):
    info = INFO[n]
    v = compute(n)
    title = f"{fmt(n)}文字の目安とテスト用文字列｜バイト数・原稿用紙換算 | モジツール"
    desc = (f"{fmt(n)}文字はどのくらい？ {info['summary']}。"
            f"UTF-8のバイト数・原稿用紙換算と、{fmt(n)}字ちょうど（前後±1字）のテスト用文字列をコピーできます。")
    notes = "\n".join(f"    <p>{p}</p>" for p in info["notes"])

    rows = [
        ("400字詰め原稿用紙", f"{fmt(v['genko_sheets'])}枚分（{fmt(v['genko_ceil'])}枚に収まる）"),
        ("20字詰めの行数", f"{fmt(v['genko_lines'])}行"),
        ("UTF-8（半角英数字）", f"{fmt(v['utf8_half'])}バイト"),
        ("UTF-8（全角かな・漢字）", f"{fmt(v['utf8_full'])}バイト"),
        ("UTF-8（絵文字・𠮷など）", f"{fmt(v['utf8_supp'])}バイト"),
        ("Shift_JIS（半角／全角）", f"{fmt(v['sjis_half'])}／{fmt(v['sjis_full'])}バイト"),
        ("UTF-16（ふつうの文字／サロゲートペア文字）", f"{fmt(v['utf16_bmp'])}／{fmt(v['utf16_supp'])}バイト"),
        ("Xでの数え方（半角／全角）", f"{fmt(v['x_half'])}／{fmt(v['x_full'])}"),
    ]
    table_rows = "\n".join(
        f'        <tr data-key="{k}"><td>{label}</td><td class="num">{val}</td></tr>'
        for k, (label, val) in zip(
            ["genko", "lines", "utf8_half", "utf8_full", "utf8_supp", "sjis", "utf16", "x"], rows)
    )

    lens = [(f"{fmt(n - 1)}字（N-1）", n - 1), (f"{fmt(n)}字（N）", n), (f"{fmt(n + 1)}字（N+1）", n + 1)]
    ts_half = "\n".join("    " + ts_item(f"半角a {lab}", "a", ln, "half") for lab, ln in lens)
    ts_full = "\n".join("    " + ts_item(f"全角あ {lab}", "あ", ln, "full") for lab, ln in lens)
    test_note = info.get("test_note", "入力欄の文字数制限のテストでは、上限ちょうど（N）に加えて、1つ少ない（N-1）・1つ多い（N+1）の3つを試すのが基本です（境界値テスト）。")

    body = f"""  <p class="breadcrumb"><a href="index.html">モジツール</a> › <a href="chars.html">文字数別</a> › {fmt(n)}字</p>
  <h1>{fmt(n)}文字の目安とテスト用文字列</h1>
  <p class="lead">{html.escape(info['summary'])}。換算表と、そのまま使えるテスト用文字列をまとめました。</p>

  <div class="doc-panel">
    <h2>{fmt(n)}文字はどんな長さ？</h2>
{notes}
{sources_html(info.get("sources", []))}    <p class="note">※仕様値は{CHECKED}時点で公式の資料を確認したものです。変更されることがあるため、利用前に各公式サイトでもご確認ください。主要サービスの上限は<a href="guide-limits.html#hayami">文字数上限の早見表</a>にまとめています。</p>
  </div>

  <div class="doc-panel">
    <h2>{fmt(n)}文字の換算表</h2>
    <div class="tbl-wrap"><table>
      <thead><tr><th>項目</th><th style="text-align:right">{fmt(n)}文字のとき</th></tr></thead>
      <tbody>
{table_rows}
      </tbody>
    </table></div>
    <p class="note">※同じ種類の文字だけで{fmt(n)}字書いた場合の値です。実際の文章は文字の種類が混ざるため、<a href="index.html">文字数カウント</a>で確認してください。</p>
  </div>

  <div class="doc-panel" id="test-strings">
    <h2>{fmt(n)}文字のテスト用文字列</h2>
    <p>{test_note}</p>
{ts_half}
{ts_full}
    <p class="note">※文字数はコードポイント単位（絵文字や𠮷も1文字）で数えています。</p>
    <a class="cta" href="index.html#testData">ほかの文字種でテストデータを作る →</a>
    <a class="cta sub" href="index.html">文字数カウントへ</a>
  </div>

  <div class="doc-panel">
    <h2>ほかの文字数</h2>
    {len_chips(n)}
    <p style="margin-top:12px"><a href="chars.html">文字数別の一覧へ</a></p>
  </div>

{FOOTER}
</div>
<div class="toast" id="toast"></div>
<script>
{TS_SCRIPT}
{SW}
</script>
</body>
</html>
"""
    return page_head(title, desc, f"{BASE_URL}chars-{n}.html", noindex=(n in NOINDEX)) + body


def build_index():
    title = "文字数別の目安とテスト用文字列（100字〜65,535字）| モジツール"
    desc = ("100・140・280・400・255・4000・65535字など、よく使う文字数ごとに、SNSやデータベースの上限・"
            "バイト数・原稿用紙換算と、ちょうどN文字のテスト用文字列をまとめています。")
    cards = "\n".join(
        f'      <li><a href="chars-{n}.html">{fmt(n)}文字</a><p>{html.escape(INFO[n]["summary"])}</p></li>'
        for n in LENGTHS
    )
    body = f"""  <p class="breadcrumb"><a href="index.html">モジツール</a> › 文字数別</p>
  <h1>文字数別の目安とテスト用文字列</h1>
  <p class="lead">よく使う文字数ごとに、上限として使われている場面・バイト数・原稿用紙換算と、ちょうどN文字のテスト用文字列をまとめました。</p>

  <div class="doc-panel">
    <h2>文字数から選ぶ</h2>
    {len_chips()}
  </div>

  <div class="doc-panel">
    <h2>一覧</h2>
    <ul class="card-list">
{cards}
    </ul>
    <p class="note">※仕様値は{CHECKED}時点で公式の資料を確認したものです。主要サービスの上限は<a href="guide-limits.html#hayami">文字数上限の早見表</a>にまとめています。</p>
    <a class="cta" href="index.html">文字数カウントへ</a>
    <a class="cta sub" href="index.html#testData">好きな文字数でテストデータを作る</a>
  </div>

{FOOTER}
</div>
<script>
{SW}
</script>
</body>
</html>
"""
    return page_head(title, desc, f"{BASE_URL}chars.html") + body


def update_sitemap():
    path = os.path.join(ROOT, "sitemap.xml")
    with open(path, encoding="utf-8") as f:
        xml = f.read()
    # 既存の chars 系URLを取り除いてから入れ直す
    xml = re.sub(r"\s*<url>\s*<loc>https://moji\.labfond\.com/chars(?:-\d+)?\.html</loc>.*?</url>",
                 "", xml, flags=re.S)
    entries = [("chars.html", "0.7")] + [(f"chars-{n}.html", "0.6") for n in LENGTHS if n not in NOINDEX]
    block = "".join(
        f"\n  <url>\n    <loc>{BASE_URL}{p}</loc>\n    <changefreq>monthly</changefreq>\n    <priority>{pr}</priority>\n  </url>"
        for p, pr in entries
    )
    xml = xml.replace("\n</urlset>", block + "\n</urlset>")
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml)


def build_limits_table():
    """guide-limits.html の早見表（表の部分）。"""
    rows = []
    for cat, target, limit, unit, src, page in LIMITS:
        name, url = SOURCES[src]
        page_link = f'<br><a class="sub-link" href="chars-{page}.html">{fmt(page)}字のページ</a>' if page else ""
        rows.append(
            f'        <tr><td data-label="分類">{html.escape(cat)}</td><td data-label="対象">{html.escape(target)}{page_link}</td>'
            f'<td class="num" data-label="上限">{html.escape(limit)}</td><td data-label="単位・数え方">{html.escape(unit)}</td>'
            f'<td data-label="出典"><a href="{html.escape(url)}" rel="noopener" target="_blank">{html.escape(name)}</a></td></tr>')
    return ("<!-- LIMITS:START -->\n"
            f'    <p class="checked">確認日：<b>{CHECKED}</b>（すべて公式の資料で確認。確認できなかったものは載せていません）</p>\n'
            '    <div class="tbl-wrap"><table class="limits">\n'
            '      <thead><tr><th>分類</th><th>対象</th><th>上限</th><th>単位・数え方</th><th>出典</th></tr></thead>\n'
            '      <tbody>\n' + "\n".join(rows) + '\n      </tbody>\n    </table></div>\n'
            "    <!-- LIMITS:END -->")


def update_limits_page():
    path = os.path.join(ROOT, "guide-limits.html")
    with open(path, encoding="utf-8") as f:
        doc = f.read()
    new, k = re.subn(r"<!-- LIMITS:START -->.*?<!-- LIMITS:END -->", lambda m: build_limits_table(), doc, flags=re.S)
    assert k == 1, "guide-limits.html に LIMITS マーカーがありません"
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)


def main():
    assert set(LENGTHS) == set(INFO), "LENGTHS と INFO のキーが一致しません"
    for n in LENGTHS:
        for k in INFO[n].get("sources", []):
            assert k in SOURCES, f"{n}: 出典キー {k} が SOURCES にありません"
    with open(os.path.join(ROOT, "chars.html"), "w", encoding="utf-8") as f:
        f.write(build_index())
    for n in LENGTHS:
        with open(os.path.join(ROOT, f"chars-{n}.html"), "w", encoding="utf-8") as f:
            f.write(build_page(n))
    update_sitemap()
    update_limits_page()
    print(f"generated chars.html + {len(LENGTHS)} pages, sitemap updated")


if __name__ == "__main__":
    main()
