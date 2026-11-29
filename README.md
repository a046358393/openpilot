# tn + Blendful + opview + 彎道 + 變道平順（sunnypilot 預編譯版）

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

> ⚠️ 這是非官方的個人分支，主要在 **comma 4 + Toyota Corolla Altis 12.5 代** 上測試。其他車款、其他裝置沒有測試過，使用風險請自行承擔。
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

| 功能 | comma 4 畫面上 | comma 3X 畫面上 | sunnylink 網頁 |
|---|---|---|---|
| Blendful | 設定 → 模型（Models）→ Blendful (Alpha) | 設定 → 模型 → Blendful (Alpha) | 轉向（Steering）→ Blendful |
| opview | 設定 → 開發者（Developer）→ opview (phone view) | （沒有，請用網頁） | 開發者（Developer）→ opview (phone view) |
| 變道平順 | （comma 4 沒有轉向設定頁，請用網頁） | 設定 → 轉向 → 變換車道 → Lane Change Smoothing | 轉向（Steering）→ 變換車道（Lane Change）→ Lane Change Smoothing |

sunnylink 網頁：<https://www.sunnylink.ai/dashboard/settings/steering>（需先在 comma 上登入 sunnylink）。
comma 畫面上的開關和網頁上的開關是**同一個設定**，在哪邊改都可以，另一邊會跟著變。網頁改完不用重開機。

### Blendful

1. 先在 **模型（Models）** 選一個**非預設的模型（tinygrad 模型）**。用預設模型時 Blendful 不會作用。
2. 打開 **Blendful (Alpha)**。

作用：車道線清楚時，在模型原本的轉向上再輕輕往車道中央修正；車道線模糊、變換車道、轉彎或閃避障礙物時會自動讓開。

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

1. 打開 **opview (phone view)**（comma 4 畫面上或 sunnylink 網頁）。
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
- comma 3X 的變換車道設定頁加上選項。

### 5. sunnylink 網頁切換
- `common/params_keys.h` 新增三個設定：`Blendful`、`LaneChangeSmoothing`（0–4）、`OpviewEnabled`。
- **重新編譯了一個檔案：`common/libparams_c.so`**（設定清單是編譯在這個檔案裡的）。在 comma 4（AGNOS 19.7）上用和官方相同的原始碼與參數編譯，對外提供的功能和官方版完全相同，只多了這三個設定。其他全部是 Python，沒有重新編譯。
- 新增 `sunnypilot/param_switch.py`：Blendful / opview 開關改用正式設定，舊版的開關檔（`/data/blendful_on`、`/data/opview_on`）會在第一次開機時自動轉過來。
- `sunnypilot/sunnylink/settings_ui.json` 與 `settings_ui_src/pages/*.yaml`：在網頁的「轉向」頁加入變道平順和 Blendful，「開發者」頁加入 opview。

### 測試
- 在 comma 4 上執行：變道平順 20 項、彎道 lead_follow 8 項與 vision_controller 34 項、自動變道 / 方向燈 / 轉向控制等原有測試、sunnylink 設定檔檢查，全部通過。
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
- opview / [opview-releases](https://github.com/herizon1054/opview-releases)：herizon1054 製作的 opview-tw App 與 comma 端參考程式（本分支的 webrtcd / opviewd 改寫自其參考程式）。
- 原本的 sunnypilot 說明文件：[README.sunnypilot.md](README.sunnypilot.md)
