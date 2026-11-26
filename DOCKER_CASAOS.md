# HyperOS Bootloader Unlocker - Linux (Debian) / Docker / CasaOS Kurulumu

Bu sürüm, orijinal Windows PyQt5 uygulamasının **Debian Linux** ve **Docker / CasaOS** üzerinde çalışan modern **WebUI** sürümüdür.

## Özellikler
- 🌐 **WebUI (Varsayılan Port: `8080`)**: Tarayıcıdan tam kontrol, canlı Pekin saati (`Asia/Shanghai`) ve geri sayım.
- 📡 **Canlı Log Akışı (SSE)**: Sayfayı kapatsanız bile container arka planda beklemeye devam eder, tekrar açtığınızda tüm logları ve durumu görürsünüz.
- 💾 **Kalıcı Ayarlar & Loglar**: Token, User ID, gelişmiş ayarlar (`/app/data/config.json`) ve log dosyaları (`/app/logs`) kalıcı olarak saklanır.
- 🍪 **Cookie Ayrıştırıcı & Token Kontrolü**: Masaüstü Chrome gerekmeden tarayıcınızdan aldığınız `Cookie` başlığını yapıştırıp otomatik doldurabilir, `Token & Yetki Durumu Kontrol Et` ile doğrulayabilirsiniz.
- 🏠 **CasaOS Uyumlu**: `casaos-compose.yml` dosyası CasaOS **Custom Install → Import** ile doğrudan içe aktarılabilir (`amd64` ve `arm64` uyumlu).

---

## 1. Debian / Ubuntu Sunucuda İmajı Oluşturma

Projeyi Debian sunucunuza kopyaladıktan sonra proje klasöründe şu komutu çalıştırın:

```bash
docker build -t hyperos-unlocker:latest .
```

> **Alternatif (Docker Compose ile doğrudan başlatma):**
> CasaOS kullanmıyorsanız tek komutla hem derleyip hem başlatabilirsiniz:
> ```bash
> docker compose up -d --build
> ```
> Ardından tarayıcıdan `http://SUNUCU_IP:8080` adresine gidin.

---

## 2. CasaOS'a Import Etme (Önerilen Yöntem)

1. Debian / CasaOS sunucunuzda SSH ile proje klasörüne girip imajı oluşturun (yerel imaj olarak CasaOS'un kullanabilmesi için):
   ```bash
   docker build -t hyperos-unlocker:latest .
   ```
   *(Not: İsterseniz kalıcı klasörlerin hazır olması için `sudo mkdir -p /DATA/AppData/hyperosunlocker/data /DATA/AppData/hyperosunlocker/logs` komutunu da çalıştırabilirsiniz.)*
2. **CasaOS Web Arayüzü**nü açın.
3. **App Store** → Sağ üstte **Custom Install** → **Import** butonuna tıklayın.
4. `casaos-compose.yml` dosyasının içeriğini yapıştırın veya dosyayı seçip yükleyin.
5. Port (`8080`, çakışma varsa istediğiniz başka bir port örn. `8880` yapabilirsiniz) ayarını onaylayıp **Submit / Install** deyin.
6. CasaOS ana ekranında **HyperOS Unlocker** simgesine tıklayarak WebUI'a erişin!

---

## 3. Port Değiştirme

Eğer `8080` portu başka bir uygulama tarafından kullanılıyorsa:
- `docker-compose.yml` içinde `"8080:8080"` yerine örneğin `"8880:8080"` yazın.
- `casaos-compose.yml` içinde `published: "8080"` ve `port_map: "8080"` değerlerini `"8880"` olarak güncelleyin (veya CasaOS kurulum ekranından dış portu değiştirin).

---

## 4. Docker Olmadan Doğrudan Debian'da Çalıştırma (Opsiyonel)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-web.txt
PORT=8080 python -m web_app.server
```
Tarayıcıdan `http://SUNUCU_IP:8080` adresine bağlanın.
