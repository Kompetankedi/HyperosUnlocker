# 🔓 HyperOS Bootloader Unlocker (WebUI & Docker Edition)

<div align="center">

![Platform](https://img.shields.io/badge/Platform-Debian%20%7C%20Docker%20%7C%20CasaOS%20%7C%20Windows-blue.svg)
![Python](https://img.shields.io/badge/Python-3.11+-green.svg)
![WebUI](https://img.shields.io/badge/WebUI-FastAPI%20%2B%20SSE-00d2ff.svg)
![Port](https://img.shields.io/badge/Default%20Port-8080-orange.svg)

**Xiaomi HyperOS cihazlar için milisaniyelik Pekin saati senkronizasyonlu Bootloader Kilit Açma Aracı — Linux (Debian), Docker ve CasaOS uyumlu WebUI sürümü.**

[Hızlı Kurulum (Docker)](#-docker-compose-ile-kurulum) • [CasaOS Import](#-casaosa-import-etme) • [Token Alma](#-token-ve-user-id-alma) • [Ayarlar](#%EF%B8%8F-ayarlar-ve-özellikler)

</div>

---

## 📌 Proje Hakkında ve Kaynak

Bu depo, **[SerdarOnline](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/)** tarafından geliştirilen ([pwnj/auto-hyperos-unlocker](https://github.com/pwnj/auto-hyperos-unlocker) temelli) **HyperOS Bootloader Unlocker v1.2** projesinin **Linux (Debian)**, **Docker** ve **CasaOS** üzerinde 7/24 çalışabilecek şekilde yeniden düzenlenmiş **WebUI** forkudur.

Orijinal Windows PyQt5 (`hyperosunlocker_gui.py`) ve CLI (`hyperosunlocker.py`) dosyaları korunmuş olup, tarayıcı üzerinden yönetilebilen hafif bir **FastAPI + Server-Sent Events (SSE)** servisi (`web_app/`) eklenmiştir.

---

## ✨ Öne Çıkan Özellikler (WebUI)

- 🌐 **Modern Karanlık Web Arayüzü:** Masaüstü ve mobil tarayıcılardan tam kontrol (`http://SUNUCU_IP:8080`).
- 📡 **Canlı Log Akışı (SSE):** İstek sürecini başlattıktan sonra tarayıcıyı kapatsanız bile container arka planda beklemeye devam eder; tekrar açtığınızda tüm logları ve geri sayımı canlı görürsünüz.
- ⏰ **NTP Pekin Saati (`Asia/Shanghai`) Senkronizasyonu:** `pool.ntp.org` ve yedek NTP sunucularıyla (`time.google.com`, `time.cloudflare.com`, `ntp.aliyun.com`) milisaniyelik senkronizasyon; uzak beklemede düşük CPU tüketimi, son saniyelerde milisaniye hassasiyeti.
- 📡 **İstekten 1 Dakika Önce Ping Testi (Toggle):** Ayarlardaki aç/kapat anahtarı ile tetiklenmeden 60 saniye önce `sgp-api.buy.mi.com` gecikmesini otomatik ölçüp loglar ve önerilen Feedtime/Thread Aralığını gösterir.
- ⚡ **Otomatik Optimizasyon:** 3 örneklemeli ping testiyle bağlantı kalitesine göre ideal `Feedtime (ms)` ve `Thread Aralığı (ms)` değerlerini otomatik uygular.
- 🍪 **Akıllı Cookie Ayrıştırıcı & Token Kontrolü:** Masaüstü tarayıcı penceresi açmadan ham `Cookie:` başlığını veya Cookie-Editor JSON çıktısını yapıştırarak `new_bbs_serviceToken` ve `userId` alanlarını doldurur; **Token & Yetki Durumu Kontrol Et** butonuyla `bl-switch/state` üzerinden hesabı doğrular.
- 💾 **Kalıcı Ayarlar & İndirilebilir Loglar:** Tüm ayarlar `/app/data/config.json` dosyasında, loglar `/app/logs/` klasöründe saklanır ve WebUI içinden `.log` olarak indirilebilir.
- 🏠 **CasaOS & Çoklu Mimari Desteği:** `python:3.11-slim-bookworm` tabanlı imaj `amd64` ve `arm64` mimarilerinde çalışır.

---

## 🐳 Docker Compose ile Kurulum (Debian / Ubuntu)

```bash
git clone https://github.com/Kompetankedi/HyperosUnlocker.git
cd HyperosUnlocker
docker compose up -d --build
```

Tarayıcınızdan erişim:
```text
http://SUNUCU_IP:8080
```

Durdurmak veya güncellemek için:
```bash
git pull
docker compose up -d --build
```

---

## 🏠 CasaOS'a Import Etme

1. Debian / CasaOS sunucunuzda SSH ile projeyi indirip yerel Docker imajını oluşturun:
   ```bash
   git clone https://github.com/Kompetankedi/HyperosUnlocker.git
   cd HyperosUnlocker
   docker build -t hyperos-unlocker:latest .
   ```
   *(İsteğe bağlı olarak veri klasörlerini önceden oluşturabilirsiniz: `sudo mkdir -p /DATA/AppData/hyperosunlocker/data /DATA/AppData/hyperosunlocker/logs`)*
2. **CasaOS Web Arayüzü**nü açın → **App Store** → Sağ üstten **Custom Install** → **Import**.
3. Depodaki [`casaos-compose.yml`](casaos-compose.yml) dosyasını yükleyin veya içeriğini yapıştırın.
4. Gerekirse dış portu (`8080`) boş bir portla değiştirip **Install** deyin.
5. CasaOS ana ekranındaki **HyperOS Unlocker** simgesinden WebUI'a erişin.

**CasaOS Güncelleme:**
```bash
cd HyperosUnlocker
git pull
docker build -t hyperos-unlocker:latest .
```
Ardından CasaOS arayüzünde uygulama kartından **⋮ → Settings → Save** yapmanız yeterlidir (`/DATA/AppData/hyperosunlocker` içindeki ayar ve loglarınız korunur).

---

## 🐍 Docker Olmadan Debian / Linux Üzerinde Çalıştırma

```bash
git clone https://github.com/Kompetankedi/HyperosUnlocker.git
cd HyperosUnlocker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-web.txt
PORT=8080 python -m web_app.server
```

---

## 🔑 Token ve User ID Alma

Headless Linux/Docker ortamında Chrome penceresi açılmadığı için token bilgisini kendi tarayıcınızdan alabilirsiniz:

1. Tarayıcınızda `https://new.c.mi.com/global/` adresine gidip Xiaomi hesabınızla giriş yapın.
2. **Yöntem A (DevTools → Application):** `F12` → **Application** → **Cookies** → `https://new.c.mi.com` altından `new_bbs_serviceToken` ve `userId` değerlerini kopyalayın.
3. **Yöntem B (Toplu Cookie Yapıştırma):** `F12` → **Network** sekmesinden bir `mi.com` isteğinin **Request Headers → Cookie** satırını tamamen kopyalayıp WebUI'daki **🍪 Cookie Yapıştır** penceresine yapıştırın; otomatik ayrıştırılır.
4. **Doğrulama:** **🔍 Token & Yetki Durumu Kontrol Et** butonuna basarak token geçerliliğini test edin.

---

## ⚙️ Ayarlar ve Özellikler

| Ayar | Aralık / Varsayılan | Açıklama |
| :--- | :--- | :--- |
| **Thread Sayısı** | `1–50` (Varsayılan: `10`) | Aynı anda gönderilecek paralel istek thread sayısı |
| **Feedtime (ms)** | `0–5000` (Varsayılan: `450`) | Pekin `00:00:00` hedefinden kaç milisaniye önce tetikleneceği |
| **1 Dk Önce Ping Testi** | Toggle (Varsayılan: Kapalı) | Tetiklenmeden 60 saniye önce `sgp-api.buy.mi.com` ping testi yapar |
| **Failover Denemesi** | `1–5` (Varsayılan: `2`) | Hata/yoğunluk durumunda yeniden deneme sayısı |
| **Thread Aralığı (ms)** | `0–50` (Varsayılan: `5`) | Her thread başlatma arasındaki gecikme |
| **İstek Timeout (sn)** | `1–10` (Varsayılan: `2.0`) | HTTP bağlantı ve okuma zaman aşımı |
| **DNS Ön Belleğe Alma** | Aktif / Pasif (Varsayılan: Aktif) | Bekleme öncesi Xiaomi API alan adlarının DNS çözümlemesini yapar |
| **NTP Sunucusu** | Varsayılan: `pool.ntp.org` | Pekin saati senkronizasyonu için birincil NTP sunucusu |

---

## 🗂️ Proje Yapısı

```text
HyperosUnlocker/
├── web_app/                  # Linux/Docker FastAPI WebUI uygulaması
│   ├── core.py               # NTP senkronizasyonu, worker motoru, ping & log yönetimi
│   ├── server.py             # FastAPI REST & SSE sunucusu
│   └── static/               # Web arayüzü (index.html, style.css, app.js)
├── Dockerfile                # Debian Bookworm (python:3.11-slim-bookworm) imaj tanımı
├── docker-compose.yml        # Standart Docker Compose kurulumu
├── casaos-compose.yml        # CasaOS Import (x-casaos) uyumlu compose dosyası
├── requirements-web.txt      # WebUI Python bağımlılıkları
├── DOCKER_CASAOS.md          # Detaylı Docker & CasaOS kurulum notları
├── hyperosunlocker_gui.py    # Orijinal Windows PyQt5 masaüstü arayüzü
├── hyperosunlocker.py        # Orijinal CLI sürümü
└── requirements.txt          # Orijinal masaüstü sürümü bağımlılıkları
```

---

## 🔌 HTTP API Uç Noktaları

- `GET /` — WebUI arayüzü
- `GET /api/health` — Container healthcheck (`{"status": "ok", "state": "..."}`)
- `GET /api/status` — Mevcut durum, Pekin saati, yapılandırma ve log arabelleği
- `GET /api/events` — Canlı durum ve log akışı (SSE)
- `POST /api/config` — Ayarları kaydetme
- `POST /api/parse-cookie` — Ham Cookie / JSON metninden Token ve User ID ayrıştırma
- `POST /api/check-token` — `bl-switch/state` üzerinden hesap durumu kontrolü
- `POST /api/optimize` — Ping testi ve otomatik Feedtime/Thread Aralığı optimizasyonu
- `POST /api/start` / `POST /api/test` / `POST /api/stop` — Zamanlanmış başlatma, anlık test ve durdurma
- `GET /api/logs/files` & `GET /api/logs/download/{filename}` — Log dosyalarını listeleme ve indirme

---

## ⚠️ Feragatname ve Lisans

- Bu araç eğitim amaçlıdır ve kullanım sorumluluğu tamamen kullanıcıya aittir.
- Xiaomi'nin bootloader başvuru şartlarının (hesap yaşı, topluluk seviyesi vb.) hesap tarafından karşılanması gerekir.
- Orijinal çekirdek yazılım ve lisans koruması: **Copyright © 2026 SerdarOnline** ([MiuiTürkiye Forum](https://forum.miuiturkiye.net/)).
- Kaynak kod kişisel kullanım için açıktır; ticari kullanım ve yazar bilgisi kaldırma yasaktır.
