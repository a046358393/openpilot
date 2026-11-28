# tn + Blendful + opview（sunnypilot 預編譯版）

這是以 sunnypilot 官方 **`tn-prebuilt`**（豐田縱向功能分支）為基礎的個人修改版，另外加入：

- **Blendful**：車道置中輔助（sunnypilot PR #2073），讓車子更貼近車道中央。
- **opview**：在 Android 手機上即時看 comma 的行車畫面（opview-tw App）。

全部都是 Python 修改，**不需要在 comma 上編譯**，安裝速度和官方預編譯版一樣快。

> ⚠️ 這是非官方的個人分支，主要在 **comma 4 + Toyota** 上測試。其他車款、其他裝置沒有測試過，使用風險請自行承擔。駕駛時請隨時注意路況，雙手保持可以接管方向盤。

---

## 安裝網址

在 comma 上選「Custom Software / 自訂軟體」，輸入：

```
installer.comma.ai/a046358393/tn-blendful-opview
```

### ⚠️ 安裝前一定要先確認 AGNOS 版本

這個分支需要 **AGNOS 19.7**（與官方 tn-prebuilt 相同）。

- 目前是 **19.7** → 直接用上面的網址安裝即可。
- 目前**比 19.7 新**（例如 20.x）→ 直接安裝會**一直卡在 comma 標誌畫面**。
  原因是 tn 內建的更新程式在新版 AGNOS 上會當掉，不是這個分支本身的問題（官方 tn-prebuilt 一樣會卡）。
  請參考下方「進階：從較新的 AGNOS 降回 19.7」。

查看 AGNOS 版本：設定 → 軟體（Software），或 SSH 進去執行 `cat /VERSION`。

---

## 功能開關

### Blendful

1. 設定 → **模型（Models）**，選擇一個**非預設的模型（tinygrad 模型）**。用預設模型時 Blendful 不會作用。
2. 在同一個模型設定頁打開 **Blendful (Alpha)** 開關。

### opview（手機看行車畫面）

1. comma 4：設定 → **開發者（Developer）** → 打開 **「opview (phone view)」**。
   （comma 3X 目前沒有這個開關的畫面。）
2. 手機安裝 opview-tw App：<https://github.com/herizon1054/opview-releases>
3. 手機和 comma 連到**同一個網路**（例如手機熱點），打開 App 就會自動找到 comma；找不到時可以手動輸入 comma 的 IP。

說明：
- 「Auto Hold」按鈕沒有移植，App 會自動隱藏。tn 本身的豐田 Auto Hold 功能照常可用。
- 路況、語音助理等功能需要自己在 App 裡填 TDX / Gemini 金鑰，請不要把金鑰公開分享。
- 多一路影像串流，天氣熱時 comma 可能比較燙。不用時可以把 opview 關掉。

---

## 進階：從較新的 AGNOS 降回 19.7

需要會用 SSH（設定 → 開發者 → 開啟 SSH，並填入自己的 GitHub 帳號）。不熟悉的話建議找有經驗的人協助。

```bash
# 1. 把這個分支下載到另一個資料夾（不影響目前的系統）
cd /data
git clone --depth 1 -b tn-blendful-opview https://github.com/a046358393/openpilot.git /data/tn_new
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
- opview / [opview-releases](https://github.com/herizon1054/opview-releases)：herizon1054 製作的 opview-tw App 與 comma 端參考程式（本分支的 webrtcd / opviewd 改寫自其參考程式）。
- 原本的 sunnypilot 說明文件：[README.sunnypilot.md](README.sunnypilot.md)
