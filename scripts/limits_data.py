"""文字数上限の早見表と、文字数別ページで使う出典のデータ。

- ここに載せるのは、公式の資料で確認できた値だけ。確認できないものは載せない。
- 値を確認し直したら CHECKED を更新し、`python3 scripts/gen_nchars.py` で
  文字数別ページと guide-limits.html の早見表を作り直す。
"""

CHECKED = "2026年12月19日"
CHECKED_ISO = "2026-12-19"

# 出典（公式の資料・一次情報）。キー → (表示名, URL)
SOURCES = {
    "x": ("X Developer Platform「Counting characters」",
          "https://docs.x.com/fundamentals/counting-characters"),
    "threads_api": ("Threads API「Posts」（Meta for Developers）",
                    "https://developers.facebook.com/documentation/threads/posts"),
    "threads_attach": ("Meta ニュースルーム（2025年9月）Threadsの長文テキスト添付",
                       "https://about.fb.com/ja/news/2025/09/attach-text-threads-posts-share-longer-perspectives/amp/"),
    "instagram": ("Instagram API「IG User Media」（Meta for Developers）",
                  "https://developers.secure.facebook.com/docs/instagram-api/reference/ig-user/media"),
    "line": ("LINEヤフー for Business「メッセージ配信の形式」",
             "https://www.lycbiz.com/jp/manual/OfficialAccountManager/broadcast-formats/"),
    "discord": ("Discord ヘルプ「Discord Account Caps, Server Caps, and More」",
                "https://support.discord.com/hc/en-us/articles/33694251638295"),
    "linkedin": ("LinkedIn ヘルプ「Differences between posting updates and publishing articles」",
                 "https://www.linkedin.com/help/linkedin/answer/86780"),
    "docomo_sms": ("NTTドコモ「SMS ご利用方法」",
                   "https://www.docomo.ne.jp/service/sms/usage/"),
    "google_snippet": ("Google 検索セントラル「検索結果のスニペットを管理する」",
                       "https://developers.google.com/search/docs/appearance/snippet"),
    "mysql_string": ("MySQL 8.4 Reference Manual「String Data Type Syntax」",
                     "https://dev.mysql.com/doc/refman/8.4/en/string-type-syntax.html"),
    "mysql_storage": ("MySQL 8.4 Reference Manual「Data Type Storage Requirements」",
                      "https://dev.mysql.com/doc/refman/8.4/en/storage-requirements.html"),
    "mysql_sqlmode": ("MySQL 8.4 Reference Manual「Server SQL Modes」",
                      "https://dev.mysql.com/doc/refman/8.4/en/sql-mode.html"),
    "oracle_limits": ("Oracle Database 19c Reference「Datatype Limits」",
                      "https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/datatype-limits.html"),
    "oracle_mss": ("Oracle Database 19c Reference「MAX_STRING_SIZE」",
                   "https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/MAX_STRING_SIZE.html"),
    "mssql_varchar": ("Microsoft Learn「char and varchar (Transact-SQL)」",
                      "https://learn.microsoft.com/en-us/sql/t-sql/data-types/char-and-varchar-transact-sql"),
    "mssql_nvarchar": ("Microsoft Learn「nchar and nvarchar (Transact-SQL)」",
                       "https://learn.microsoft.com/en-us/sql/t-sql/data-types/nchar-and-nvarchar-transact-sql"),
    "excel": ("Microsoft サポート「Excel の仕様と制限」",
              "https://support.microsoft.com/en-us/office/1672b34d-7043-467e-8e27-269d656771c3"),
    "ext4": ("Linux Kernel Documentation「ext4 Directory Entries」",
             "https://docs.kernel.org/filesystems/ext4/directory.html"),
    "ntfs": ("Microsoft The Old New Thing（2025年6月11日）",
             "https://devblogs.microsoft.com/oldnewthing/20250611-00/?p=111262"),
}

# 早見表の行：(分類, 対象, 上限, 単位・数え方, 出典キー, 関連する文字数別ページ or None)
LIMITS = [
    ("SNS・メッセージ", "X（旧Twitter）の投稿", "280",
     "重み付きで数える。日本語・絵文字は1つ2、URLは長さにかかわらず23", "x", 280),
    ("SNS・メッセージ", "Threads の投稿", "500",
     "API の説明では、絵文字は UTF-8 のバイト数で数える", "threads_api", 500),
    ("SNS・メッセージ", "Threads の添付テキスト", "10,000", "文字", "threads_attach", 10000),
    ("SNS・メッセージ", "Instagram のキャプション", "2,200",
     "文字。API の説明では、ハッシュタグ30個・@タグ20個まで", "instagram", 2200),
    ("SNS・メッセージ", "LINE公式アカウントのテキストメッセージ", "500", "文字（吹き出し1つあたり）", "line", 500),
    ("SNS・メッセージ", "Discord のメッセージ", "2,000", "文字（有料の Nitro は4,000）", "discord", 2000),
    ("SNS・メッセージ", "LinkedIn の投稿", "3,000", "文字", "linkedin", None),
    ("SNS・メッセージ", "SMS（ドコモ）", "70／670",
     "全角。1通は全角70字（半角160字）、対応機種では最大全角670字（半角1,530字）", "docomo_sms", 160),
    ("ウェブ", "Google 検索の説明文（meta description）", "上限なし",
     "長さの上限はなく、検索結果では端末の幅に合わせて省略される", "google_snippet", 120),
    ("データベース", "MySQL の VARCHAR(M)", "M＝0〜65,535",
     "M は文字数。ただし1行の合計は65,535バイトまで", "mysql_string", 255),
    ("データベース", "MySQL の TEXT 型", "65,535", "バイト", "mysql_storage", 65535),
    ("データベース", "Oracle の VARCHAR2", "4,000", "バイト（MAX_STRING_SIZE = EXTENDED なら32,767）", "oracle_limits", 4000),
    ("データベース", "SQL Server の varchar(n)", "n＝1〜8,000", "n はバイト数", "mssql_varchar", 8000),
    ("データベース", "SQL Server の nvarchar(n)", "n＝1〜4,000", "n は2バイト単位（サロゲートペア文字は1字で2単位）", "mssql_nvarchar", 8000),
    ("ソフト・OS", "Excel の1セル", "32,767", "文字", "excel", 32767),
    ("ソフト・OS", "Linux（ext4）のファイル名", "255", "バイト（UTF-8 の日本語なら85字）", "ext4", 255),
    ("ソフト・OS", "Windows（NTFS）のファイル名", "255", "文字（UTF-16の単位。パスの1要素あたり）", "ntfs", 255),
]
