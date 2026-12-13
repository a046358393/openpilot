# tn + Blendful + opview + 彎道 + 變道平順 + 台灣道路調整（sunnypilot 預編譯版）

這是以 sunnypilot 官方 **`tn-prebuilt`**（豐田縱向控制功能分支）為基礎的個人修改版。
官方原有的功能全部保留，另外加了下面這些（詳細內容見「[和官方 tn-prebuilt 的差異](#和官方-tn-prebuilt-的差異)」）：

| 功能 | 一句話說明 | 預設 |
|---|---|---|
| **Blendful** | 車道置中輔助，讓車子更貼近車道中央 | 關 |
| **opview** | 用 Android 手機即時看 comma 的行車畫面 | 關 |
| **彎道跟車** | 有前車時跟著前車過彎，不會在彎道前自己減速太多 | 一直開著 |
| **較柔和的彎道減速** | SCC 視覺彎道減速改成比較早、比較緩 | 跟著 SCC-Vision 開關 |
| **變道平順** | 自動變換車道時方向盤轉得比較慢、比較穩，可選 5 段 | 關（＝原廠） |
| **sunnylink 網頁切換** | Blendful、opview、變道平順都可以在 sunnylink 網頁上開關 | — |
| **停在機車停等區後面** | 紅燈前面沒車時，比模型原本的停車點再往後停 5 公尺 | 一直開著（實驗模式） |
| **打燈轉彎減速** | 打方向燈、那一邊前面有路口時，提早減速到約 25 km/h | 一直開著（需路口資料檔） |
| **急彎中不補油門** | 方向盤轉超過 10° 開始限制加速，超過 30° 不加速 | 一直開著 |
| **lead_view** | 前車減速立刻反應，前車加速慢慢跟上 | 一直開著 |
| **分心提醒放寬** | 第一段分心提醒從 5 秒延長到 7 秒，第二、三段不變 | 一直開著 |
| **讀取油電電池電量** | 讀取 Toyota 油電電池電量 %，目前只記錄、不控制 | — |
| **Blendful 靠左閃路邊** | 市區最右車道、高速公路最內線，車子在車道內往左偏約 20 公分 | 跟著 Blendful 開關 |
| **前車沒加速就不猛加** | 市區跟車時前車沒在加速，我們只慢慢靠近，不再猛衝後又煞車 | 一直開著 |
| **前車慢就滑行接近** | 前車比我們慢或在煞車時，遠遠的（雷達約 130 公尺內）就放油門滑行過去 | 一直開著 |

> ⚠️ 這是非官方的個人分支，**只在 comma 4 + Toyota Corolla Altis 12.5 代** 上測試過，說明也都以 comma 4 為準。其他車款、其他裝置沒有測試過，使用風險請自行承擔。
> 駕駛時請隨時注意路況，雙手保持可以接管方向盤。

---

## 安裝

### 步驟 1：先確認 AGNOS 版本（很重要）

這個分支需要 **AGNOS 19.7**（和官方 tn-prebuilt 相同）。

查看方式：comma 設定 → **軟體（Software）**，或 SSH 進去執行 `cat /VERSION`。

| 目前的 AGNOS | 怎麼做 |
|---|---|
| **19.7** | 直接做步驟 2。 |
| **比 19.7 舊** | 直接做步驟 2，安裝時會自動更新到 19.7（約 1 GB，請接穩定的 Wi-Fi 和電源）。 |
| **比 19.7 新**（例如 20.x） | **不要直接安裝**，否則會一直卡在 comma 標誌畫面。請先看下方「[進階：從較新的 AGNOS 降回 19.7](#進階從較新的-agnos-降回-197)」。這不是本分支的問題，官方 tn-prebuilt 也一樣會卡。 |

### 步驟 2：安裝

1. comma 設定 → **軟體（Software）** → **解除安裝（Uninstall）**，重開機後會進到安裝畫面。
   （全新的 comma 開機就是安裝畫面，可以跳過這步。）
2. 選 **Custom Software / 自訂軟體**，輸入：

   ```
   installer.comma.ai/a046358393/tn-blendful-opview-sunnylink
   ```

3. 等它下載完成並重開機。這是預編譯版，**不需要在 comma 上編譯**，大約和安裝官方版一樣快。
4. 第一次開機後請到設定裡確認車款、校正等，和官方版相同。

### 從我之前的分支升級（tn-blendful-opview 等）

直接用上面的網址重新安裝即可。之前在 comma 上打開的 **Blendful / opview 開關狀態會自動保留**（第一次開機時會從舊版的開關檔轉過來）。

如果會用 SSH，也可以不解除安裝、保留舊版當備份：

```bash
cd /data
git clone --depth 1 -b tn-blendful-opview-sunnylink https://github.com/a046358393/openpilot.git /data/openpilot_new
# 車子熄火時再做下面三行
mv /data/openpilot /data/openpilot_backup
mv /data/openpilot_new /data/openpilot
sudo reboot
```

想換回舊版：把 `/data/openpilot_backup` 換回 `/data/openpilot` 再重開機。

---

## 功能開關在哪裡

| 功能 | comma 4 畫面上 | sunnylink 網頁 |
|---|---|---|
| Blendful | 設定 → 模型（Models）→ Blendful (Alpha) | 轉向（Steering）→ Blendful |
| opview | 設定 → 開發者（Developer）→ opview (phone view) | 開發者（Developer）→ opview (phone view) |
| 變道平順 | （comma 4 沒有轉向設定頁，請用網頁） | 轉向（Steering）→ 變換車道（Lane Change）→ Lane Change Smoothing |

sunnylink 網頁：<https://www.sunnylink.ai/dashboard/settings/steering>（需先在 comma 上登入 sunnylink）。
comma 畫面上的開關和網頁上的開關是**同一個設定**，在哪邊改都可以，另一邊會跟著變。網頁改完不用重開機。

### Blendful

1. 先在 **模型（Models）** 選一個**非預設的模型（tinygrad 模型）**。用預設模型時 Blendful 不會作用。
2. 打開 **Blendful (Alpha)**。

作用：車道線清楚時，在模型原本的轉向上再輕輕往車道中央修正；車道線模糊、變換車道、轉彎或閃避障礙物時會自動讓開。

**靠左閃路邊（跟著 Blendful 一起開關）**

| 情況 | 什麼時候作用 | 往左偏多少 |
|---|---|---|
| 市區最右車道（右邊就是路邊，閃路邊停車和機車） | 15～55 km/h | 約 20 公分 |
| 高速公路最內線（左邊就是護欄或路肩） | 75 km/h 以上 | 約 20 公分 |

- 用模型看到的路邊判斷「是不是最右／最內車道」；路邊看不清楚時不作用。
- 車道太窄時會少偏一點：左邊至少留 35 公分（高速公路 50 公分）。
- 偏移是慢慢加上去的（約 4 秒），閃避障礙物時會先放掉。

### 變道平順（Lane Change Smoothing）

只影響**自動變換車道**（打方向燈後由系統換車道）。直線行駛、過彎都不受影響。

| 段數 | 大約變道時間 | 說明 |
|---|---|---|
| Off（關） | 約 4 秒 | 原廠行為 |
| Fast（快） | 約 4.7 秒 | 稍微柔和 |
| Medium（中） | 約 5.8 秒 | 建議先從這段開始試 |
| Slow（慢） | 約 6.9 秒 | |
| Extra Slow（超慢） | 約 8 秒 | 最柔和 |

時間是估計值，實際會依車速、車道寬度不同。變道快結束時的回正動作不受限制，所以車子會穩穩停在新車道上，不會甩過頭。
段數越慢，系統也會多給一點時間（最多多 3 秒），避免變道做到一半被逾時取消。

### opview（手機看行車畫面）

1. 打開 **opview (phone view)**（comma 畫面上或 sunnylink 網頁）。
2. 手機安裝 opview-tw App：<https://github.com/herizon1054/opview-releases>
3. 手機和 comma 連到**同一個網路**（例如手機熱點），打開 App 會自動找到 comma；找不到時可以手動輸入 comma 的 IP。

說明：
- 「Auto Hold」按鈕沒有移植，App 會自動隱藏。tn 本身的豐田 Auto Hold 功能照常可用。
- 路況、語音助理等功能需要自己在 App 裡填 TDX / Gemini 金鑰，請不要把金鑰公開分享。
- 多一路影像串流，天氣熱時 comma 可能比較燙。不用時可以把 opview 關掉。

### 彎道跟車、較柔和的彎道減速

不用另外開，裝好就有：
- **有前車時**：跟著前車過彎，只在彎道真的太急（側向加速度超過 3.0 m/s²）時才自己減速。不會因為地圖或視覺預測到前方有彎就先大幅減速，而被後車貼近或和前車拉開太遠。
- **沒有前車時**（SCC-Vision 有開）：彎道減速提早開始、減得比較緩（側向加速度上限 2.5 m/s²），急彎仍會較快減速。

### 停在機車停等區後面

台灣路口的機車停等區在汽車停止線和斑馬線之間。前面沒有車時，模型常把停等區的前緣當成停止線，整台車停在停等區上。

- 開**實驗模式**、前面沒有車、模型要停車時，會比模型原本的停車點**再往後 5 公尺**停（最多額外減速 1.5 m/s²）。
- 前面有車在排隊時，照一般跟車停，不會作用。
- **打左轉燈時不作用**：左轉專用道前面沒有機車停等區，照模型原本的位置停。
- 停好後，要等模型連續 0.5 秒判斷可以走才會放開，不會因為畫面閃一下就往前衝。
- 車速 80 km/h 以上不作用。

### 打燈轉彎減速

Toyota 一踩煞車定速就會解除，所以以前右轉車速太快時只能自己接手。這個功能用地圖上的路口判斷打燈是**轉彎**還是**換車道**：

- 打方向燈的前 2 秒內判斷：那一邊前面大約 **4～11 秒**內有路口（50 km/h 時約 55～150 公尺），就當作轉彎。20～50 km/h 時有在減速、100 公尺內有路口，也當作轉彎。
- 轉彎：在路口前 30 公尺降到約 **25 km/h**，最大減速 1.5 m/s²。
- 換車道（那一邊沒有路口、太早或太晚打燈、60 km/h 以上）：不減速。
- **踩油門**、方向燈熄掉、過了路口，或駕駛自己轉方向盤時就停止。
- 左右轉都有效。需要 openpilot 在控制油門煞車（定速跟車開啟）才會作用。
- 需要 GPS 定位，隧道、高架橋下、大樓多的地方可能不準。地圖上沒畫的小路找不到。巷子也算路口，所以要轉的大路前面有巷子時會比較早減速。

**需要路口資料檔（沒有這個檔案時功能不會作用，其他功能照常）：**

1. 在電腦上下載台灣地圖：<https://download.geofabrik.de/asia/taiwan-latest.osm.pbf>（約 330 MB）。
2. 在電腦上產生路口資料檔（約 7 MB、57 萬個路口）：

   ```bash
   pip install osmium numpy
   python openpilot/tools/build_junctions.py taiwan-latest.osm.pbf junctions_tw.npz
   ```

3. 複製到 comma 的 `/data/media/0/osm/junctions_tw.npz`（例如用 `scp`），重開機。

### 急彎中不補油門

路口 90 度轉彎時，前車先轉走，openpilot 眼前沒車就會想回到設定速度，在彎中補油門。現在：

- 方向盤轉超過 **10°** 開始限制加速，超過 **30°** 就不加速（只維持速度或減速）。
- 從停止起步時（例如等左轉時方向盤已經轉著）還是可以輕輕起步（最多 0.5 m/s²），不會卡住不動。
- 方向盤回正後才恢復加速。高速公路彎道和換車道時方向盤都在 10° 以內，不受影響。

### lead_view（跟車反應）

移植自 [henryopen/openpilot](https://github.com/henryopen/openpilot)。改變的是給跟車控制看的前車資料：

- **前車減速**：立刻相信，比較早開始減速。
- **前車加速**：慢慢相信（約 1 秒延遲），避免前車一動就猛衝。前車明顯開走時則立刻跟上。
- 雷達把同一台車當成兩台時會合併。
- 實際 MPC 模擬（走走停停 10 分鐘 × 6 次）：「先加速又煞車」的次數減少約 20%，前車急煞時最近距離從 4.4 公尺增加到 4.7 公尺，跟車距離大約多 1 公尺。

### 前車沒加速就不猛加

2026-12-06 市區實測：前車明明沒在加速（甚至在慢下來），openpilot 只看到「前面空很大」就加速到 +0.75～+1.0，3 秒後又要煞車。現在：

- 只在 **60 km/h 以下、前車在 60 公尺內** 作用。
- 前車沒在加速或在減速：我們最多加速 **0.3 m/s²**，慢慢靠過去。
- 前車在加速（例如紅燈轉綠起步）：照前車的加速度再多 0.3 跟上，起步不會變慢。
- 前車比我們快很多：允許加速到大約 4 秒內把速度跟上。
- 前車比我們慢、而且已經在靠近它：不再加速，最多維持速度（離太遠時仍會輕輕加速追上，不會一直落後）。
- 只限制加速，**不會讓車子去煞車**。

### 前車慢就滑行接近

像有經驗的駕駛一樣：看到前面的車比較慢，就先放油門滑過去，而不是加速追上再煞車。

- **什麼時候開始滑行**（20 km/h 以上、前車在 130 公尺內）：
  - 前車比我們慢 5 km/h 以上，而且現在開始滑行剛好來得及把速度降到跟前車一樣（不會太早，否則會落後太遠又要再加速）；或
  - 雷達看到前車在煞車（減速超過 0.8 m/s²）。
- **滑行時**：完全不給油門，像放開油門那樣慢慢減速（約 -0.3 m/s²，會依上下坡調整；下坡不會越滑越快，上坡最多 -0.6）。油電車會順便回充電池。
- **什麼時候結束**：速度降到跟前車差不多（只快 1 km/h 以內），或前車開始加速。開始和結束的門檻不同，所以不會一直開開關關。
- 距離太近需要煞車時，系統照樣會煞；滑行只是取代不該踩的油門。

### 前方遠處有車，也讓模型為紅燈減速

模型（例如 TCPv3）其實常常看得到紅燈，但要靠 **DEC（Dynamic Experimental Control，自動切換模式）** 切到「模型模式」車子才會照著減速。官方規則是只要前方有車，就不准切過去，所以前面 30 公尺有一台車時，紅燈常常停不下來，只能自己煞。

- 現在改成：前車在 **20 公尺外**，而且**沒有比我們慢**（慢不到 1 m/s）時，不擋模型減速。
- 前車近、或前車在減速時，照官方規則不變。
- 切到模型模式時，系統還是會跟前車保持距離，不會因此靠太近。
- 用 2026-12-13 兩趟紀錄試算（約 77 分鐘、11 次紅燈停車）：多抓到 1 次紅燈，平均提早 4～8 秒開始減速；多出 1 次很輕的減速（35 km/h 時 -0.3，像放開油門）。
- 只有 DEC 和實驗模式都打開時才有作用。

### 建議打開：Stopping Controller（停車不點頭）

油電 Altis 用原廠停車方式時，停住那一刻會明顯點頭：最後 0.4 秒系統反而越踩越重（2026-12-06：要求 -0.30 → 停住時 -0.74，車身減速瞬間到 -1.12）。
tn 內建的 **Stopping Controller** 專門處理這個：5 km/h 以下照車速慢慢放輕煞車，最後 1 km/h 只留 -0.3，確認車輪停住後才慢慢補煞車把車固定；起步時也慢慢放開煞車。

- 預設是關的，comma 4 螢幕上**沒有這個開關**，請到 sunnylink 網頁 → 開關（Toggles）→ **Stopping Controller** 打開。
- 下次發動車子才會生效。

**本分支加強：煞比較重進站也不點頭**（2026-12-11）
打開後慢慢停已經不點頭了（車身晃動 0.08），但停前煞得比較重時還會點頭（0.5～0.6）。原因是車子的煞車大約慢 0.4 秒才跟上：系統在 1 km/h 已經放到 -0.30，車身實際還在 -0.4，車輪一停就往回彈。
現在 5 km/h 以下會用「0.4 秒後的車速」來決定煞車要多輕：減速越重，越早放輕；慢慢停的幾乎不變。實際紀錄（12/8 之後那趟點頭的停車）：放到 -0.30 的時間從停前 0.4 秒提早到停前 0.8 秒。前車太近、需要更重的煞車時，還是照系統規劃的煞，不會因此變輕。

### 分心提醒放寬

臉部監控第一段提醒從 **5 秒延長到 7 秒**。第二、三段提醒和其他監控規則都和官方相同，不能關閉。

### 讀取油電電池電量

從車上訊號（0x380 第 7 個位元組）讀取油電電池電量 %，存在 `carStateSP.hvSoc`（讀不到時是 0）。
在 Altis 上對照過儀表：剛發動 40% 是 3 格，跑高速 46～49% 是 7 格，大約 2% 一格。**目前只記錄，不拿來控制加速。**

> 曾經試過讓 Eco 模式在 20 km/h 以下盡量用電起步、並依電量調整，實際上路後起步和跟車太慢，**已經改回官方 tn 原本的 Eco**。

---

## 和官方 tn-prebuilt 的差異

以官方 `sunnypilot/tn-prebuilt`（sunnypilot v2026.10.10，AGNOS 19.7）為基礎，修改的內容如下。路徑都在 `openpilot/` 底下。

### 1. Blendful（車道置中輔助）
- 來源：sunnypilot PR #2073（選擇性移植到 tn）。
- 新增 `sunnypilot/modeld_v2/blendful.py`、畫面顯示 `selfdrive/ui/sunnypilot/onroad/blendful.py`。
- 修改 `sunnypilot/modeld_v2/modeld.py`（在模型輸出的轉向上疊加 Blendful）、cereal 的 `ModelDataV2SP` 欄位、模型設定頁的開關。

### 2. opview（手機看行車畫面）
- `system/webrtc/webrtcd.py` 改用 opview 參考版本（加上隱私模式與「只允許同一個區域網路連線」的限制）。
- 新增 `sunnypilot/opview/opviewd.py`（App 用的資料服務，port 5088）。
- `system/manager/process_config.py`：opview 開啟時，行車中多跑 webrtcd / stream_encoderd，並一直跑 opviewd。

### 3. 彎道跟車、較柔和的彎道減速
- 新增 `sunnypilot/selfdrive/controls/lib/smart_cruise_control/lead_follow.py`。
- 修改 `sunnypilot/selfdrive/controls/lib/longitudinal_planner.py`：跟車時不採用 SCC-Vision / SCC-Map 的彎道目標速度，改由 lead_follow 判斷。
- 修改 `smart_cruise_control/vision_controller.py`：側向加速度上限 2.5 m/s²、一般收緊速率 1.0、急彎收緊速率 2.0。

### 4. 變道平順
- 來源：[zoompilot](https://github.com/zoompilot/openpilot) 的 Lane Change Smoothing（MIT 授權，作者 Zeph Leggett），移植到 tn。
- 新增 `sunnypilot/selfdrive/controls/lib/lane_change_smoothing.py`：變換車道時限制轉向曲率的變化速度（側向急動度）。
- 修改 `selfdrive/controls/controlsd.py`、`sunnypilot/selfdrive/controls/controlsd_ext.py`（接上限制）、`sunnypilot/selfdrive/controls/lib/auto_lane_change.py` 和 `selfdrive/controls/lib/desire_helper.py`（依段數延長變道逾時）。

### 5. sunnylink 網頁切換
- `common/params_keys.h` 新增三個設定：`Blendful`、`LaneChangeSmoothing`（0–4）、`OpviewEnabled`。
- **重新編譯了一個檔案：`common/libparams_c.so`**（設定清單是編譯在這個檔案裡的）。在 comma 4（AGNOS 19.7）上用和官方相同的原始碼與參數編譯，對外提供的功能和官方版完全相同，只多了這三個設定。其他全部是 Python，沒有重新編譯。
- 新增 `sunnypilot/param_switch.py`：Blendful / opview 開關改用正式設定，舊版的開關檔（`/data/blendful_on`、`/data/opview_on`）會在第一次開機時自動轉過來。
- `sunnypilot/sunnylink/settings_ui.json` 與 `settings_ui_src/pages/*.yaml`：在網頁的「轉向」頁加入變道平順和 Blendful，「開發者」頁加入 opview。

### 6. 停在機車停等區後面
- 新增 `sunnypilot/selfdrive/controls/lib/early_stop.py`（參考 henryopen 的 junction_handoff：過濾模型停車判斷的閃爍、停車點用推算延續、停好後確認 0.5 秒才放開）。
- 修改 `selfdrive/controls/lib/longitudinal_planner.py`：實驗模式（e2e）的加速目標經過 early_stop；打左轉燈時不作用。

### 7. 打燈轉彎減速
- 來源：henryopen/openpilot 的 turn_slow / turn_ahead 概念。
- 新增 `sunnypilot/mapd/junction_ahead.py`（每秒用 GPS 位置查前方左右的路口，寫入暫存檔）、`sunnypilot/selfdrive/controls/lib/turn_slow.py`（判斷轉彎或換車道並計算減速）、`tools/build_junctions.py`（在電腦上產生路口資料檔）。
- 修改 `sunnypilot/mapd/live_map_data/osm_map_data.py`（接上路口查詢）、`selfdrive/controls/lib/longitudinal_planner.py`（轉彎時壓低定速加速目標）。

### 8. 急彎中不補油門
- 修改 `selfdrive/controls/lib/longitudinal_planner.py`：依方向盤角度（扣掉偏移量）限制正的加速目標，10° 以下不限制、30° 以上為 0；4 m/s 以下保留 0.5 m/s² 讓車子能起步。

### 9. lead_view
- 新增 `sunnypilot/selfdrive/controls/lib/lead_view.py`（來自 henryopen/openpilot，GAP_BAND 先關閉、跟車距離依目前的跟車個性）。
- 修改 `selfdrive/controls/lib/longitudinal_planner.py`：MPC 改用 lead_view 處理過的前車資料。

### 10. 分心提醒放寬
- 修改 `selfdrive/monitoring/policy.py`：`_VISION_POLICY_ALERT_1_TIMEOUT` 從 5 秒改為 7 秒。

### 11. 讀取油電電池電量
- `opendbc/car/toyota/carstate.py`：油電車多讀 `HYBRID_BATTERY`（0x380，不檢查是否持續收到，沒有這個訊號的車只會讀到 0，不會報錯）。
- `opendbc/sunnypilot/car/toyota/carstate_ext.py`、`opendbc/car/structs.py`、`cereal/custom.capnp`：新增 `CarStateSP.hvSoc`。
- 另外修正 tn 原本的 `accel_controller/tests/test_accel_controller.py`：引擎熄火的 Eco 加速表要用它自己的車速點比對。

### 12. Blendful 靠左閃路邊
- 修改 `sunnypilot/modeld_v2/blendful.py`：新增 `_side_bias` / `_update_bias`，用模型的路邊位置判斷最右（市區）或最內（高速）車道，在置中目標上加最多 0.20 m 往左的偏移，每秒最多變化 0.05 m，閃避時歸零。
- 新增 `sunnypilot/modeld_v2/tests/test_blendful_side_bias.py`（8 項）。

### 13. 前車沒加速就不猛加
- 修改 `selfdrive/controls/lib/longitudinal_planner.py`：新增 `lead_accel_cap`，60 km/h 以下、前車 60 m 內時，加速上限為 max(0.3, 前車加速度 + 0.3, (前車速度 − 本車速度) / 4 秒)。
- 前車比我們慢、而且目前的速度差 10 秒內就能縮短多出來的距離時，加速上限為 0（距離拉太開時仍可輕輕加速追上）。

### 14. 前車慢就滑行接近
- 修改 `selfdrive/controls/lib/longitudinal_planner.py`：新增 `LeadCoast`（有開始／結束兩個門檻）。前車慢 5 km/h 以上且 (速度差)² / (2 × 滑行減速度) ≥ 0.5 × (距離 − 前車速度下的跟車距離)，或雷達前車 aLeadK < -0.8 時，加速上限改為依坡度的滑行減速度（夾在 -0.6～0）。
- `selfdrive/controls/tests/test_lead_accel_cap.py`：13、14 兩項共 16 項測試。

### 15. 前方遠處有車也讓模型為紅燈減速
- 修改 `sunnypilot/selfdrive/controls/lib/dec/dec.py`：leadOne 的 dRel > 20 m 且 vLead ≥ vEgo − 1 m/s 時，不產生 lead veto（已確認的 veto 也立刻解除）。
- `dec/tests/test_dynamic_controller.py` 新增 3 項測試，DEC 測試共 45 項通過。

### 測試
- 在 comma 4 上執行：變道平順 20 項、彎道 lead_follow 8 項與 vision_controller 34 項、自動變道 / 方向燈 / 轉向控制等原有測試、sunnylink 設定檔檢查，全部通過。
- 加速控制、停車控制、Toyota、跟車距離等 87 項：除了 2 項 `test_accel_controller_closed_loop` 以外全部通過。這 2 項在官方 tn 原本的程式上也一樣失敗，和本分支的修改無關。
- 路口資料檔在 comma 上查詢正常；打燈減速用模擬測試（50 km/h、路口 100 公尺外，左右轉都在路口前 30 公尺降到約 26 km/h）。
- 急彎不補油門用 2026-12-05 的實際行車紀錄模擬：兩次 90 度轉彎中的補油門（最大 0.94 m/s²）會被壓到 0，40 km/h 以上的路段完全不受影響。
- 靠左閃路邊：用 2026-12-05 的行車紀錄重算，市區約 24%、高速約 31% 的時間有作用，平均偏 0.20 m；新增 8 項測試在 comma 上通過。
- 前車沒加速就不猛加：用 2026-12-06 的行車紀錄重算，只在市區跟車約 6% 的時間起作用（平均少 0.26 m/s²），紅燈轉綠前車加速離開時不受影響；新增 5 項測試在 comma 上通過。原有的跟車距離模擬（test_following_distance）在 comma 上本身就無法執行（官方版也一樣），所以沒有跑。
- 前車慢就滑行接近：用 2026-12-06 的行車紀錄（含雷達的前車加速度）重算，市區跟車約 14% 的時間在滑行，每分鐘約 1 次、每次中位數 3.4 秒；前車比我們慢或在煞車時還在給油門的比例從 13% 降到 2%。
- 跟車模擬（`test_following_distance`、`test_longitudinal`）在 comma 上要用獨立設定執行（`OpenpilotPrefix`），否則會讀到車機的外接 GPS 設定而卡住。這樣執行 24 組：只有 2 組「停下後重新起步」沒通過，裝這些功能之前的版本也一樣，和本分支的修改無關。
- 滑行模擬：50 km/h 接近 100 公尺外時速 25 的前車，原本先加速 +0.62 再煞 -0.76，現在完全不加速、只滑行 -0.3；前車從 40 煞到 20，最重煞車 -1.36 → -1.26；紅燈轉綠前車起步到 50 km/h，跟車距離和原本一樣。
- 實際上路測試仍在進行中。

---

## 換回其他版本

- **用 SSH 保留了備份**：把備份資料夾換回 `/data/openpilot` 再重開機。
- **沒有備份**：設定 → 軟體 → 解除安裝，再輸入其他版本的安裝網址（例如官方 `sunnypilot/tn-prebuilt`）。

---

## 進階：從較新的 AGNOS 降回 19.7

需要會用 SSH（設定 → 開發者 → 開啟 SSH，並填入自己的 GitHub 帳號）。不熟悉的話建議找有經驗的人協助。

```bash
# 1. 把這個分支下載到另一個資料夾（不影響目前的系統）
cd /data
git clone --depth 1 -b tn-blendful-opview-sunnylink https://github.com/a046358393/openpilot.git /data/tn_new
cd /data/tn_new

# 2. 刷入 AGNOS 19.7（約 1 GB，時間較久，不要斷電）
PYTHONPATH=/data/tn_new python openpilot/common/hardware/comma/agnos.py openpilot/common/hardware/comma/agnos.json

# 3. 驗證並切換到新刷好的系統分割區
PYTHONPATH=/data/tn_new python openpilot/common/hardware/comma/agnos.py --verify openpilot/common/hardware/comma/agnos.json

# 4. 換上新的 openpilot（舊的保留成備份），然後重開機
mv /data/openpilot /data/openpilot_old
mv /data/tn_new /data/openpilot
sudo reboot
```

想回到原本的版本：把 `/data/openpilot_old` 換回 `/data/openpilot` 再重開機（若原本的版本需要較新的 AGNOS，它會自己更新）。

---

## 來源與致謝

- [sunnypilot](https://github.com/sunnypilot/sunnypilot)：`tn-prebuilt` 分支與 Blendful（PR #2073）。MIT 授權，見 [LICENSE.md](LICENSE.md)。
- [zoompilot](https://github.com/zoompilot/openpilot)：Lane Change Smoothing（Zeph Leggett，MIT 授權）。
- [henryopen/openpilot](https://github.com/henryopen/openpilot)：lead_view，以及機車停等區停車、打燈轉彎減速的做法參考。
- 路口資料：© [OpenStreetMap](https://www.openstreetmap.org/copyright) 貢獻者（ODbL 授權），透過 [Geofabrik](https://download.geofabrik.de/) 下載。
- opview / [opview-releases](https://github.com/herizon1054/opview-releases)：herizon1054 製作的 opview-tw App 與 comma 端參考程式（本分支的 webrtcd / opviewd 改寫自其參考程式）。
- 原本的 sunnypilot 說明文件：[README.sunnypilot.md](README.sunnypilot.md)
