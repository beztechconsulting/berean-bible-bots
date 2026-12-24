# LXX–MT Divergence: Pluses, Minuses and the Verb-Form Map

Where the Septuagint (Rahlfs, CenterBLC edition) diverges from the Masoretic Text (WLC via MACULA Hebrew), at verse level and word level, plus how Hebrew verb forms map to Greek verb forms and a comparison of the two Greek Daniels.

## Contents

- [Key Observations](#key-observations)
- [Method and Caveats](#method-and-caveats)
- [Verse-Level Pluses and Minuses by Book](#verse-level-pluses-and-minuses-by-book)
- [MT-Only and LXX-Only Verses in the Most Affected Books](#mt-only-and-lxx-only-verses-in-the-most-affected-books)
- [Word-Level Divergence by Book](#word-level-divergence-by-book)
- [Most Divergent Verses](#most-divergent-verses)
- [Hebrew → Greek Verb Forms](#hebrew-greek-verb-forms)
- [Greek → Hebrew Verb Forms](#greek-hebrew-verb-forms)
- [Hebrew Form × Greek Form Matrix](#hebrew-form-greek-form-matrix)
- [Old Greek vs. Theodotion Daniel](#old-greek-vs-theodotion-daniel)
- [Data Files](#data-files)

## Key Observations

- **233 MT verses have no LXX counterpart** and **121 LXX verses have no MT counterpart** (verse level, after reconciling the three numbering traditions). Before reconciliation the raw mismatch was 2,083 and 1,789, almost all of it numbering, not text.
- The MT-only verses concentrate in **Jeremiah** (65), **1 Samuel** (39), **1 Kings** (20), **Proverbs** (19): Jeremiah's shorter Greek text (8:11–12, 10:6–8, 10, 17:1–4, 29:16–20, 33:14–26, 39:4–13, 51:44–49, 52:28–30), the shorter LXX David-and-Goliath story (1 Sam 17:12–31, 41, 50, 55–58; 18:1–5, 10–11, 17–19, 30), and the Kings miscellanies.
- The LXX-only verses are dominated by the Daniel additions (3:24–90), Psalm 151, and the Exodus tabernacle account.
- Word-level divergence (Hebrew content words whose Greek counterpart is not found in the mapped LXX verse) is highest in **Esther** (52%), **Daniel** (48%), **Lamentations** (35%), **Job** (34%) and lowest in Ecclesiastes (11%), Song of Songs (16%), Haggai (16%); the OT-wide figure is 24%. Treat these as upper bounds (see caveats).
- **Verb forms:** wayyiqtol → aorist active indicative 64%; yiqtol → future indicative 48% and aorist subjunctive 11%; the infinitive absolute is rendered by a cognate dative noun 20% of the time (θανάτῳ ἀποθανεῖσθε) and by a participle 16%.
- **Daniel:** the Old Greek is 1.43× the length of Theodotion in chapter 4 and 0.60× in chapter 5; the two agree most closely in chapters 7–12.

## Method and Caveats

- **Verse map.** STEPBible's TVTMS table gives the English ↔ Hebrew ↔ Greek numbering for every passage where the traditions differ. Because the CenterBLC edition does not follow the Greek tradition uniformly, each MT verse's candidates are tested against the text: the LXX verse that contains the most of the Greek words MACULA attaches to that verse's Hebrew tokens wins. A verse whose aligned Greek words are found nowhere in the book is a minus; an LXX verse no MT verse maps to is a plus.
- **Word level.** Content words only (verbs, nouns, adjectives, adverbs). MACULA's alignment is not exhaustive, so a Hebrew word can lack a Greek link even when the LXX translates it; word-level percentages are therefore upper bounds, useful for ranking chapters and verses for manual study.
- **Form map.** The Greek form MACULA attaches to a Hebrew token is looked up in the mapped LXX verse to recover its parse (fallback: the most common parse of that form in the book, then corpus-wide). `unknown` means the form could not be found.
- **Recensions.** Only Rahlfs' Old Greek and Theodotion Daniel are available; Hexaplaric and Lucianic readings need the Göttingen apparatus, which is not freely redistributable.
- References in the tables are MT numbering unless marked English. Use `/verse-map` to convert.

## Verse-Level Pluses and Minuses by Book

| Code   | Book          |   MT verses |   MT-only (LXX minus) |   LXX-only (LXX plus) |
|:-------|:--------------|------------:|----------------------:|----------------------:|
| Gen    | Genesis       |        1533 |                     0 |                     1 |
| Exo    | Exodus        |        1213 |                    15 |                    11 |
| Lev    | Leviticus     |         859 |                     0 |                     1 |
| Num    | Numbers       |        1289 |                     0 |                     0 |
| Deu    | Deuteronomy   |         959 |                     0 |                     4 |
| Jos    | Joshua        |         658 |                     8 |                     1 |
| Jdg    | Judges        |         618 |                     0 |                     0 |
| Rut    | Ruth          |          85 |                     0 |                     0 |
| 1Sa    | 1 Samuel      |         811 |                    39 |                     0 |
| 2Sa    | 2 Samuel      |         695 |                     0 |                     0 |
| 1Ki    | 1 Kings       |         817 |                    20 |                     3 |
| 2Ki    | 2 Kings       |         719 |                     0 |                     0 |
| 1Ch    | 1 Chronicles  |         943 |                    13 |                     0 |
| 2Ch    | 2 Chronicles  |         822 |                     1 |                     0 |
| Ezr    | Ezra          |         280 |                     0 |                     0 |
| Neh    | Nehemiah      |         405 |                    15 |                     1 |
| Est    | Esther        |         167 |                     3 |                     0 |
| Job    | Job           |        1070 |                     3 |                     2 |
| Psa    | Psalms        |        2527 |                     1 |                     9 |
| Pro    | Proverbs      |         915 |                    19 |                     3 |
| Ecc    | Ecclesiastes  |         222 |                     0 |                     0 |
| Sng    | Song of Songs |         117 |                     0 |                     0 |
| Isa    | Isaiah        |        1291 |                     3 |                     1 |
| Jer    | Jeremiah      |        1364 |                    65 |                     6 |
| Lam    | Lamentations  |         154 |                     5 |                     3 |
| Ezk    | Ezekiel       |        1273 |                     6 |                     2 |
| Dan    | Daniel        |         357 |                    17 |                    73 |
| Hos    | Hosea         |         197 |                     0 |                     0 |
| Jol    | Joel          |          73 |                     0 |                     0 |
| Amo    | Amos          |         146 |                     0 |                     0 |
| Oba    | Obadiah       |          21 |                     0 |                     0 |
| Jon    | Jonah         |          48 |                     0 |                     0 |
| Mic    | Micah         |         105 |                     0 |                     0 |
| Nam    | Nahum         |          47 |                     0 |                     0 |
| Hab    | Habakkuk      |          56 |                     0 |                     0 |
| Zep    | Zephaniah     |          53 |                     0 |                     0 |
| Hag    | Haggai        |          38 |                     0 |                     0 |
| Zec    | Zechariah     |         211 |                     0 |                     0 |
| Mal    | Malachi       |          55 |                     0 |                     0 |
|        | **Total**     |       23213 |                   233 |                   121 |

## MT-Only and LXX-Only Verses in the Most Affected Books

MT numbering; English numbering differs in Psalms, Joel, Malachi and a few other places.

### Jeremiah

- **MT only (65):** 2:1, 7:1, 8:11-12, 10:6-8, 10:10, 11:7, 17:1-4, 25:14, 27:1, 27:7, 27:13, 27:21, 29:16-20, 30:10-11, 30:15, 30:22, 33:14-26, 39:4-13, 46:1, 46:26, 48:45-47, 49:6, 51:45-48, 52:2-3, 52:28-30
- **LXX only (6):** 25:7, 25:20, 30:11, 32:13, 32:21, 34:19

### 1 Samuel

- **MT only (39):** 13:1, 17:12-31, 17:41, 17:50, 17:55-58, 18:1-5, 18:10-11, 18:17-19, 18:30, 23:12

### 1 Kings

- **MT only (20):** 6:11-13, 6:18, 7:22, 7:31, 11:39, 12:17, 13:27, 14:7-9, 14:14-16, 14:18-20, 15:6, 15:32
- **LXX only (3):** 7:38, 7:50, 11:25

### Exodus

- **MT only (15):** 25:6, 32:9, 35:8, 35:18, 37:11, 37:14, 37:19, 37:22, 37:24-27, 40:7, 40:11, 40:28
- **LXX only (11):** 37:1, 38:9-10, 38:14-16, 38:19, 39:7, 39:9, 39:11, 39:21

### Proverbs

- **MT only (19):** 4:7, 8:33, 11:4, 15:31, 16:1, 16:3, 18:23-24, 19:1-2, 20:14-19, 21:5, 22:6, 23:23
- **LXX only (3):** 16:7-8, 18:8

### Daniel

- **MT only (17):** 4:3, 4:6, 4:21-22, 4:25, 4:30, 5:14-15, 5:18-22, 5:24-25, 5:27-28
- **LXX only (73):** 3:24-79, 3:81-90, 4:21, 4:24-25, 4:28, 4:33-34, 5:0

### Nehemiah

- **MT only (15):** 3:7, 3:38, 11:16, 11:20-21, 11:28-29, 11:32-35, 12:3-6
- **LXX only (1):** 12:3

### Joshua

- **MT only (8):** 6:4, 8:13, 8:26, 10:15, 10:43, 13:33, 20:4-5
- **LXX only (1):** 22:21

### Psalms

- **MT only (1):** 116:14
- **LXX only (9):** 48:9, 73:5, 151:1-7

### Job

- **MT only (3):** 23:14, 24:19, 33:24
- **LXX only (2):** 24:19, 33:24

## Word-Level Divergence by Book

![Word-level divergence by book](lxx-mt-divergence-by-book.png)

| Book   |   Hebrew content words |   unmatched |   unmatched % |   LXX content words |   unmatched (LXX side) |   unmatched % (LXX side) |
|:-------|-----------------------:|------------:|--------------:|--------------------:|-----------------------:|-------------------------:|
| Gen    |                  15635 |        2890 |          18.5 |               16250 |                   3290 |                     20.2 |
| Exo    |                  12644 |        3155 |          25   |               13045 |                   3413 |                     26.2 |
| Lev    |                   8822 |        1733 |          19.6 |                9293 |                   2060 |                     22.2 |
| Num    |                  12655 |        2432 |          19.2 |               13110 |                   2640 |                     20.1 |
| Deu    |                  10921 |        1945 |          17.8 |               11277 |                   2187 |                     19.4 |
| Jos    |                   7847 |        2459 |          31.3 |                8730 |                   3313 |                     37.9 |
| Jdg    |                   7556 |        1401 |          18.5 |               15710 |                   9457 |                     60.2 |
| Rut    |                    961 |         170 |          17.7 |                1021 |                    184 |                     18   |
| 1Sa    |                  10218 |        2371 |          23.2 |               10032 |                   2153 |                     21.5 |
| 2Sa    |                   8591 |        1575 |          18.3 |                9066 |                   1939 |                     21.4 |
| 1Ki    |                  10123 |        2540 |          25.1 |               19301 |                  11656 |                     60.4 |
| 2Ki    |                   9594 |        1677 |          17.5 |                9736 |                   1721 |                     17.7 |
| 1Ch    |                   8765 |        1835 |          20.9 |                8756 |                   1725 |                     19.7 |
| 2Ch    |                  10589 |        2050 |          19.4 |               10783 |                   2262 |                     21   |
| Ezr    |                   2973 |         482 |          16.2 |                2941 |                    437 |                     14.9 |
| Neh    |                   4200 |         959 |          22.8 |                3958 |                    697 |                     17.6 |
| Est    |                   2384 |        1246 |          52.3 |                3050 |                   1938 |                     63.5 |
| Job    |                   6779 |        2308 |          34   |                7551 |                   2844 |                     37.7 |
| Psa    |                  16859 |        4122 |          24.4 |               17537 |                   4555 |                     26   |
| Pro    |                   6280 |        1923 |          30.6 |                7504 |                   2953 |                     39.4 |
| Ecc    |                   2296 |         258 |          11.2 |                2363 |                    290 |                     12.3 |
| Sng    |                   1014 |         162 |          16   |                1074 |                    195 |                     18.2 |
| Isa    |                  14359 |        4355 |          30.3 |               14644 |                   4567 |                     31.2 |
| Jer    |                  17294 |        5001 |          28.9 |               15211 |                   3025 |                     19.9 |
| Lam    |                   1350 |         471 |          34.9 |                1348 |                    427 |                     31.7 |
| Ezk    |                  14700 |        4021 |          27.4 |               14302 |                   3606 |                     25.2 |
| Dan    |                   4705 |        2249 |          47.8 |                5257 |                   2770 |                     52.7 |
| Hos    |                   1942 |         411 |          21.2 |                2028 |                    475 |                     23.4 |
| Jol    |                    803 |         169 |          21   |                 826 |                    179 |                     21.7 |
| Amo    |                   1680 |         364 |          21.7 |                1725 |                    392 |                     22.7 |
| Oba    |                    240 |          56 |          23.3 |                 244 |                     56 |                     23   |
| Jon    |                    522 |         100 |          19.2 |                 537 |                    115 |                     21.4 |
| Mic    |                   1173 |         276 |          23.5 |                1225 |                    317 |                     25.9 |
| Nam    |                    494 |         140 |          28.3 |                 513 |                    151 |                     29.4 |
| Hab    |                    561 |         151 |          26.9 |                 588 |                    169 |                     28.7 |
| Zep    |                    655 |         145 |          22.1 |                 653 |                    151 |                     23.1 |
| Hag    |                    475 |          77 |          16.2 |                 495 |                     96 |                     19.4 |
| Zec    |                   2463 |         441 |          17.9 |                2511 |                    474 |                     18.9 |
| Mal    |                    677 |         113 |          16.7 |                 720 |                    143 |                     19.9 |

## Most Divergent Verses

Verses with at least 8 Hebrew content words and the lowest share found in the mapped LXX verse (MT-only verses excluded; references in English numbering).

| Book   | Ref (Eng)   | LXX ref   |   Hebrew content words |   matched % | Hebrew words not matched                                                                                                             | LXX words not linked                                                                                                                                                                                                                                                                                                                                |
|:-------|:------------|:----------|-----------------------:|------------:|:-------------------------------------------------------------------------------------------------------------------------------------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Dan    | 5:11        | 5:11      |                     25 |           0 | אִיתַ֨י גְּבַ֜ר מַלְכוּת ר֣וּחַ אֱלָהִ֣ין קַדִּישִׁין֮ יוֹמֵ֣י אֲב נַהִיר֧וּ שָׂכְלְתָנ֛וּ חָכְמָ֥ה חָכְמַת־ אֱלָהִ֖ין הִשְׁתְּכַ֣חַת מַלְכּ נְבֻֽכַדְנֶצַּר֙ אֲב אֲב מַלְכּ רַ֧ב חַרְטֻמִּ֣ין אָֽשְׁפִ֗ין כַּשְׂדָּאִין֙ גָּזְרִ֔ין הֲקִימ | εἶπε βασιλεῖ ἄνθρωπος ἐπιστήμων ἦν σοφὸς ὑπερέχων πάντας σοφοὺς Βαβυλῶνος                                                                                                                                                                                                                                                                           |
| Dan    | 4:18        | 4:15      |                     20 |           0 | דְּנָה֙ חֶלְמ חֲזֵ֔ית מַלְכּ נְבוּכַדְנֶצַּ֑ר בֵּלְטְשַׁאצַּ֜ר פִּשְׁר אֱמַ֗ר קֳבֵל֙ כָּל־ חַכִּימֵ֣י מַלְכוּת לָֽא־ יָכְלִ֤ין הוֹדָ֣עֻת פִּשְׁר כָּהֵ֔ל רֽוּחַ־ אֱלָהִ֥ין קַדִּישִׁ֖ין                              | οὕτως εἶπε ῥίζαν μίαν ἄφετε γῇ θηρίων γῆς ὄρεσι χόρτον βοῦς νέμηται                                                                                                                                                                                                                                                                                 |
| Dan    | 4:34        | 4:31      |                     20 |           0 | קְצָ֣ת יֽוֹמַיּ נְבוּכַדְנֶצַּ֜ר עַיְנ שְׁמַיּ נִטְלֵ֗ת מַנְדְּע יְת֔וּב עִלָּא בָּרְכֵ֔ת שַׁבְּחֵ֣ת הַדְּרֵ֑ת חַ֥י עָלְמ שָׁלְטָנ שָׁלְטָ֣ן עָלַ֔ם מַלְכוּת דָּ֥ר דָֽר                                         | συντελείας λόγου φωνὴν οὐρανοῦ ἤκουσε λέγεται Ναβουχοδονοσορ βασιλεῦ βασιλεία Βαβυλῶνος ἀφῄρηταί ἑτέρῳ δίδοται ἐξουθενημένῳ ἀνθρώπῳ οἴκῳ καθίστημι βασιλείας ἐξουσίαν δόξαν τρυφήν παραλήψεται ἐπιγνῷς ἐξουσίαν ἔχει θεὸς οὐρανοῦ βασιλείᾳ ἀνθρώπων βούληται δώσει ἡλίου ἀνατολῆς βασιλεὺς ἕτερος εὐφρανθήσεται οἴκῳ κρατήσει δόξης ἰσχύος ἐξουσίας |
| Dan    | 6:15        | 6:16      |                     19 |           0 | אדַ֙יִן֙ גֻּבְרַיּ אִלֵּ֔ךְ הַרְגִּ֖שׁוּ מַלְכּ אָמְרִ֣ין מַלְכּ מַלְכּ דַּ֤ע דָת֙ מָדַ֣י פָרַ֔ס כָל־ אֱסָ֥ר קְיָ֛ם מַלְכּ יְהָקֵ֖ים לָ֥א הַשְׁנָיָֽה                                                   | οὐκ ἠδύνατο ἐξελέσθαι                                                                                                                                                                                                                                                                                                                               |
| Ezk    | 34:27       | 34:27     |                     18 |           0 | נָתַן֩ עֵ֨ץ שָּׂדֶ֜ה פִּרְי אָ֙רֶץ֙ תִּתֵּ֣ן יְבוּל הָי֥וּ אַדְמָת בֶ֑טַח יָדְע֞וּ יְהוָ֗ה שִׁבְר מֹט֣וֹת עֻלּ הִ֨צַּלְתִּ֔י יַּ֖ד עֹבְדִ֥ים                                                        | ξύλα πεδίῳ δώσει καρπὸν γῆ δώσει ἰσχὺν κατοικήσουσιν γῆς ἐλπίδι εἰρήνης γνώσονται εἰμι κύριος συντρῖψαί ζυγὸν ἐξελοῦμαι χειρὸς καταδουλωσαμένων                                                                                                                                                                                                     |
| Deu    | 4:25        | 4:25      |                     17 |           0 | תוֹלִ֤יד בָּנִים֙ בְנֵ֣י בָנִ֔ים נוֹשַׁנְתֶּ֖ם אָ֑רֶץ הִשְׁחַתֶּ֗ם עֲשִׂ֤יתֶם פֶּ֙סֶל֙ תְּמ֣וּנַת כֹּ֔ל עֲשִׂיתֶ֥ם רַ֛ע עֵינֵ֥י יְהוָֽה־ אֱלֹהֶ֖י הַכְעִיס                                               | γεννήσῃς υἱοὺς υἱοὺς υἱῶν χρονίσητε γῆς ἀνομήσητε ποιήσητε γλυπτὸν ὁμοίωμα παντὸς ποιήσητε πονηρὰ κυρίου θεοῦ παροργίσαι                                                                                                                                                                                                                            |
| Deu    | 28:64       | 28:64     |                     17 |           0 | הֱפִֽיצ יְהוָה֙ כָל־ עַמִּ֔ים קְצֵ֥ה אָ֖רֶץ קְצֵ֣ה אָ֑רֶץ עָבַ֨דְתָּ שָּׁ֜ם אֱלֹהִ֣ים אֲחֵרִ֗ים לֹא־ יָדַ֛עְתָּ אֲבֹתֶ֖י עֵ֥ץ אָֽבֶן                                                          | διασπερεῖ κύριος θεός πάντα ἔθνη ἄκρου γῆς ἄκρου γῆς δουλεύσεις ἐκεῖ θεοῖς ἑτέροις ξύλοις λίθοις οὐκ ἠπίστω πατέρες                                                                                                                                                                                                                                 |
| 1Ch    | 28:15       | 28:15     |                     17 |           0 | מִשְׁקָ֞ל מְנֹר֣וֹת זָּהָ֗ב נֵרֹֽתֵי זָהָ֔ב מִשְׁקַל־ מְנוֹרָ֥ה מְנוֹרָ֖ה נֵרֹתֶ֑י מְנֹר֨וֹת כֶּ֤סֶף מִשְׁקָל֙ מְנוֹרָ֣ה נֵרֹתֶ֔י עֲבוֹדַ֖ת מְנוֹרָ֥ה מְנוֹרָֽה                                           | λυχνιῶν ὁλκὴν ἔδωκεν λύχνων                                                                                                                                                                                                                                                                                                                         |

## Hebrew → Greek Verb Forms

Top Greek renderings of each Hebrew verb form (whole OT; percentages of aligned tokens).

**wayyiqtol** — aorist active indicative 64%; unknown 10%; aorist passive indicative 8%; aorist middle indicative 7%; imperfect active indicative 2%; aorist active participle 2%

**qatal** — aorist active indicative 45%; unknown 12%; aorist passive indicative 8%; aorist middle indicative 6%; perfect active indicative 5%; present active indicative 5%

**yiqtol** — future active indicative 22%; future middle indicative 19%; unknown 12%; aorist active subjunctive 11%; future passive indicative 7%; aorist active indicative 4%

**weqatal** — future active indicative 36%; future middle indicative 25%; unknown 14%; future passive indicative 6%; aorist active subjunctive 5%; aorist active indicative 2%

**imperative** — aorist active imperative 52%; unknown 13%; present active imperative 8%; aorist middle imperative 5%; present middle imperative 4%; aorist passive imperative 4%

**jussive** — aorist active subjunctive 18%; aorist active imperative 12%; present active imperative 12%; present middle imperative 8%; unknown 8%; future middle indicative 6%

**cohortative** — future active indicative 22%; aorist active subjunctive 19%; future middle indicative 19%; unknown 17%; future passive indicative 5%; aorist passive subjunctive 4%

**participle active** — present active participle 28%; present active indicative 12%; unknown 9%; present middle participle 8%; noun (nominative) 4%; present middle indicative 3%

**infinitive construct** — aorist active infinitive 32%; present active participle 18%; present active infinitive 12%; unknown 8%; noun (accusative) 4%; aorist active indicative 3%

**infinitive absolute** — noun (dative) 20%; present active participle 16%; unknown 8%; aorist active indicative 8%; present middle participle 6%; noun (accusative) 4%

## Greek → Hebrew Verb Forms

Which Hebrew forms lie behind each Greek verb form (whole OT).

**aorist indicative** — wayyiqtol 52%; qatal 38%; yiqtol 3%; pronominal 1%; infinitive construct 1%; participle active 1%

**future indicative** — yiqtol 52%; weqatal 31%; qatal 4%; cohortative 2%; common 2%; pronominal 2%

**aorist subjunctive** — yiqtol 58%; weqatal 10%; jussive 8%; qatal 5%; infinitive construct 5%; cohortative 4%

**present participle** — participle active 48%; infinitive construct 20%; common 10%; adjective 6%; infinitive absolute 3%; qatal 3%

**perfect participle** — qal participle passive 27%; common 20%; qal participle active 17%; niphal participle active 6%; adjective 5%; pual participle passive 4%

**aorist infinitive** — infinitive construct 83%; yiqtol 4%; common 4%; qatal 2%; pronominal 2%; prep 1%

## Hebrew Form × Greek Form Matrix

![Hebrew form × Greek form heatmap](ot-lxx-morph-map.png)

Row percentages; Greek forms with fewer than 300 aligned tokens omitted (full table in the CSV).

| Hebrew form          |   aorist active indicative |   future active indicative |   future middle indicative |   present active participle |   aorist active imperative |   aorist passive indicative |   aorist active subjunctive |   present active indicative |   aorist middle indicative |   aorist active infinitive |   future passive indicative |   imperfect active indicative |   perfect active indicative |   aorist active participle |   present middle participle |   present active infinitive |   present middle indicative |   present active imperative |   adjective (nominative) |   aorist passive subjunctive |   noun (accusative) |   conjunction |   noun (nominative) |   imperfect middle indicative |   perfect middle participle |   present middle imperative |
|:---------------------|---------------------------:|---------------------------:|---------------------------:|----------------------------:|---------------------------:|----------------------------:|----------------------------:|----------------------------:|---------------------------:|---------------------------:|----------------------------:|------------------------------:|----------------------------:|---------------------------:|----------------------------:|----------------------------:|----------------------------:|----------------------------:|-------------------------:|-----------------------------:|--------------------:|--------------:|--------------------:|------------------------------:|----------------------------:|----------------------------:|
| wayyiqtol            |                       71.3 |                        0.5 |                        0.4 |                         0.4 |                        0.1 |                         8.5 |                         0.2 |                         1.5 |                        8.2 |                        0.1 |                         0.1 |                           2.7 |                         0.2 |                        2.4 |                         0   |                         0   |                         0.5 |                         0   |                      0.1 |                          0   |                 0.1 |           1.7 |                 0.3 |                           0.7 |                         0   |                         0   |
| qatal                |                       54.4 |                        1.9 |                        1.7 |                         0.8 |                        0.3 |                         9.7 |                         1   |                         5.7 |                        7.8 |                        0.3 |                         0.5 |                           4   |                         6.3 |                        1.1 |                         0.3 |                         0.1 |                         0.8 |                         0.1 |                      0.8 |                          0.3 |                 0.2 |           0.1 |                 0.4 |                           1   |                         0.3 |                         0   |
| yiqtol               |                        5   |                       27.2 |                       23.5 |                         0.8 |                        1.9 |                         1   |                        13.1 |                         4.5 |                        1   |                        0.8 |                         8.9 |                           1.7 |                         0.5 |                        0.7 |                         0.3 |                         0.1 |                         2.1 |                         0.8 |                      0.5 |                          3.1 |                 0.3 |           0.4 |                 0.3 |                           0.7 |                         0.1 |                         0.6 |
| participle active    |                        3.4 |                        1.5 |                        1.3 |                        36.6 |                        0.3 |                         0.6 |                         0.5 |                        16.1 |                        0.4 |                        0.2 |                         0.3 |                           3.4 |                         1.4 |                        2.9 |                        10.6 |                         0.4 |                         4.3 |                         0   |                      3.9 |                          0.2 |                 2.6 |           0.4 |                 4.9 |                           1.9 |                         1.8 |                         0.2 |
| weqatal              |                        2.5 |                       43.1 |                       30.7 |                         0.4 |                        2.1 |                         0.2 |                         5.9 |                         0.6 |                        0.4 |                        0.3 |                         6.9 |                           1.2 |                         0.2 |                        1   |                         0.1 |                         0.1 |                         0.2 |                         0.3 |                      0.4 |                          1   |                 0.2 |           1.7 |                 0.1 |                           0.2 |                         0   |                         0.2 |
| infinitive construct |                        4.2 |                        0.7 |                        0.3 |                        23.4 |                        0.3 |                         0.7 |                         2.8 |                         0.6 |                        0.4 |                       41.8 |                         0.2 |                           0.6 |                         0.1 |                        0.8 |                         0.5 |                        15.4 |                         0.4 |                         0   |                      0.1 |                          0.7 |                 4.9 |           0.4 |                 0.6 |                           0.2 |                         0.1 |                         0   |
| imperative           |                        1.9 |                        1.4 |                        0.9 |                         0.4 |                       69.7 |                         0.3 |                         0.6 |                         1.1 |                        0.4 |                        0.5 |                         0.4 |                           0.2 |                         0.2 |                        1.9 |                         0.2 |                         0.1 |                         0.6 |                        10.8 |                      0.3 |                          0.7 |                 0.3 |           1.6 |                 0.3 |                           0   |                         0.1 |                         5.1 |
| jussive              |                        0.5 |                        6.2 |                        7.5 |                         0.1 |                       15.9 |                         0.3 |                        24.8 |                         1.8 |                        0.4 |                        1.7 |                         2.3 |                           0.1 |                         0.5 |                        0.1 |                         0.1 |                         0.1 |                         2.2 |                        15.9 |                      0   |                          6.7 |                 0.1 |           0.8 |                 0.4 |                           0.1 |                         0   |                        11.3 |
| participle passive   |                        1.7 |                        0.6 |                        0   |                         5.9 |                        0.3 |                         2.5 |                         0.3 |                         0.8 |                        0.3 |                        0   |                         1.1 |                           0.2 |                         0.8 |                        0   |                         9.8 |                         0.2 |                         2.5 |                         0.2 |                     23.3 |                          0.2 |                 4.5 |           1.4 |                 3.9 |                           0.3 |                        39.3 |                         0   |
| cohortative          |                        1.5 |                       28.2 |                       24.3 |                         0.5 |                        1.2 |                         2   |                        24.5 |                         0.2 |                        0.5 |                        0.2 |                         5.9 |                           0.5 |                         0.2 |                        2.5 |                         0   |                         0.2 |                         0.7 |                         0.2 |                      0   |                          5.4 |                 0.5 |           0   |                 0.2 |                           0.5 |                         0   |                         0   |
| infinitive absolute  |                       12.6 |                        4   |                        3   |                        27.5 |                        6.2 |                         1   |                         2   |                         2.5 |                        1.2 |                        1   |                         1.2 |                           2.7 |                         0.2 |                        5.2 |                         9.9 |                         2   |                         1   |                         3   |                      1.2 |                          0.7 |                 6.4 |           1.2 |                 1.5 |                           1.2 |                         0.5 |                         1   |

## Old Greek vs. Theodotion Daniel

![Daniel OG vs Theodotion](daniel-og-vs-theodotion.png)

|   Chapter |   MT verses |   OG tokens |   Th tokens |   OG/Th |   mean lemma similarity |   verses absent in OG |   verses absent in Th |
|----------:|------------:|------------:|------------:|--------:|------------------------:|----------------------:|----------------------:|
|         1 |          21 |         515 |         523 |    0.98 |                   0.416 |                     0 |                     0 |
|         2 |          49 |        1283 |        1273 |    1.01 |                   0.469 |                     0 |                     0 |
|         3 |          33 |        1869 |         981 |    1.91 |                   0.444 |                     0 |                     1 |
|         4 |          34 |        1295 |         903 |    1.43 |                   0.25  |                     6 |                     5 |
|         5 |          30 |         508 |         841 |    0.6  |                   0.181 |                    11 |                     0 |
|         6 |          29 |         873 |         801 |    1.09 |                   0.288 |                     0 |                     1 |
|         7 |          28 |         718 |         732 |    0.98 |                   0.503 |                     0 |                     0 |
|         8 |          27 |         670 |         734 |    0.91 |                   0.519 |                     0 |                     0 |
|         9 |          27 |         831 |         833 |    1    |                   0.51  |                     0 |                     0 |
|        10 |          21 |         553 |         539 |    1.03 |                   0.577 |                     0 |                     0 |
|        11 |          45 |        1064 |        1198 |    0.89 |                   0.409 |                     0 |                     0 |
|        12 |          13 |         322 |         331 |    0.97 |                   0.479 |                     0 |                     0 |

## Data Files

- [lxx-mt-divergence-by-book.csv](lxx-mt-divergence-by-book.csv) — per-book verse and word-level figures
- [lxx-mt-only-verses.csv](lxx-mt-only-verses.csv) — every MT verse with no LXX counterpart
- [lxx-only-verses.csv](lxx-only-verses.csv) — every LXX verse with no MT counterpart
- [lxx-morph-matrix.csv](lxx-morph-matrix.csv) — Hebrew form × Greek form (row %)
- [daniel-og-vs-th.csv](daniel-og-vs-th.csv) — per-chapter Old Greek vs. Theodotion

Built by `scripts/both/intertextuality/build_lxx_mt_divergence_report.py`.