# 🖥 Server Monitor Bot

Serverin (RHEL virtual maşının) CPU, RAM və diskini izləyən, problem olanda Telegram-a xəbər göndərən bot.
DevOps qrup layihəsi — **2-ci variant (avtomatlaşdırma)**, mövzu: **Server monitorinqi**.

**Bot:** `@anar_server_monitor_bot`  
**Komanda:** Anar Babayev, Turan Kərimli, Ülvi Nəsibov

## Nə edir?

| Funksiya | Təsvir |
|---|---|
| `/status` | CPU, RAM, disk, uptime, load average |
| `/disk` | Hər diskin ətraflı vəziyyəti |
| `/top` | Ən çox CPU/RAM işlədən 5 proses |
| `/net` | Şəbəkə trafiki və swap |
| `/alerts` | Hədlər və aktiv problemlər |
| `/mute 30`, `/unmute` | Xəbərdarlıqları müvəqqəti susdurmaq |
| `/menu` | Düyməli menyu (inline keyboard) |
| Avtomatik yoxlama | Hər 60 saniyədən bir. Hədd keçiləndə ⚠️, düzələndə ✅ mesaj |
| Gündəlik hesabat | Hər gün 09:00-da serverin vəziyyəti |
| İcazə | Yalnız `ALLOWED_USER_IDS`-dəki adamlara cavab verir, yad cəhdləri adminə bildirir |
| Davamlılıq | Xəta botu dayandırmır; VM restart olanda konteyner özü qalxır |

## Nə ilə yazılıb?

- **Python 3.12**
- **python-telegram-bot 21** — Telegram API + JobQueue (cədvəl)
- **psutil** — sistem göstəriciləri
- **Docker + Docker Compose** — konteynerləşdirmə
- **GitHub Actions** — CI (test + build) və istəyə görə CD (self-hosted runner)
- **RHEL 9** virtual maşın

## Arxitektura

![Arxitektura](docs/architecture.png)

```mermaid
flowchart LR
    Dev[Komanda] -->|git push| GH[GitHub repo]
    GH --> CI[GitHub Actions: test + build]
    CI -.->|deploy| Runner[Self-hosted runner]
    subgraph VM[RHEL VM]
        Systemd[systemd: docker.service] --> Docker[Docker Engine]
        Docker --> Bot[Konteyner: monitor-bot]
        Runner -->|docker compose up -d --build| Bot
        Host[/proc və / :ro/] --> Bot
    end
    Bot <-->|HTTPS 443, long polling| TG[Telegram Bot API]
    TG <--> User[İcazəli istifadəçi]
```

**Proqramı nə işə salır?** VM açılanda `systemd` Docker-i başladır, Docker isə `restart: always` olduğuna görə konteyneri qaldırır.
Konteynerin içində bot daim işləyir, `JobQueue` hər 60 saniyədən bir yoxlama, hər səhər isə hesabat işini özü başladır.

## Quraşdırma (RHEL 9)

```bash
# 1. Docker və git
git clone https://github.com/ababayev11-create/server-monitor-bot.git
cd server-monitor-bot
./scripts/install_docker_rhel.sh
# terminaldan çıxıb yenidən girin

# 2. Layihəni /opt-a köçürün (istəyə görə)
sudo mv ~/server-monitor-bot /opt/ && sudo chown -R $USER: /opt/server-monitor-bot
cd /opt/server-monitor-bot

# 3. Gizli ayarlar
cp .env.example .env
nano .env        # TELEGRAM_BOT_TOKEN və ALLOWED_USER_IDS yazın

# 4. İşə salın
docker compose up -d --build
docker compose ps
docker compose logs -f
```

Token: Telegram-da **@BotFather** → `/newbot`. Öz ID-niz: **@userinfobot**-a yazın.

## Ayarlar (`.env`)

| Dəyişən | Default | İzah |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | — | BotFather-dən alınan token (məcburi) |
| `ALLOWED_USER_IDS` | — | Bota yaza bilən Telegram ID-ləri, vergüllə (məcburi) |
| `ALERT_CHAT_IDS` | = ALLOWED | Xəbərdarlıqların gedəcəyi chat-lar (qrup ID də ola bilər) |
| `SERVER_NAME` | rhel-server | Mesajlarda görünən ad |
| `DISK_PATHS` | `/` | Yoxlanacaq disklər |
| `CPU_THRESHOLD` / `RAM_THRESHOLD` / `DISK_THRESHOLD` | 85 / 85 / 80 | Faizlə hədlər |
| `CPU_CONSECUTIVE` | 3 | CPU neçə ardıcıl yoxlamada yüksək olsa xəbər versin |
| `CHECK_INTERVAL` | 60 | Yoxlama intervalı (san). 120-dən çox etməyin (healthcheck) |
| `ALERT_COOLDOWN` | 1800 | Problem davam edirsə, neçə saniyədən bir təkrar yazsın |
| `DAILY_REPORT_TIME` | 09:00 | Gündəlik hesabat vaxtı |
| `TZ` | Asia/Baku | Saat qurşağı |

## Test və demo

```bash
pip install -r requirements.txt pytest && pytest -q     # unit testlər

./scripts/demo_disk_fill.sh 85      # diski 85%-ə qədər doldurur → ⚠️ gəlir
rm -f /var/tmp/demo_fill.bin        # təmizləyir → ✅ gəlir
./scripts/demo_cpu_load.sh 240      # CPU-nu 4 dəqiqə yükləyir

sudo reboot                          # VM qalxanda bot "🟢 işə düşdü" yazır
```

## CI/CD

`.github/workflows/ci-cd.yml`:
1. **test** — Python kodu kompilyasiya olunur, `pytest` işləyir.
2. **build** — Docker image qurulur.
3. **deploy** — `main`-ə push olanda VM-dəki self-hosted runner `git pull` + `docker compose up -d --build` edir.
   Aktiv etmək üçün: repo → Settings → Actions → Runners → runner-i VM-ə quraşdırın; Variables-da `DEPLOY_ENABLED=true` və `DEPLOY_PATH=/opt/server-monitor-bot` yazın.

## Təhlükəsizlik

- Token və ID-lər yalnız `.env`-dədir, `.env` `.gitignore`-dadır, repoda `.env.example` var.
- Bot yad istifadəçiyə cavab vermir, cəhdi log-a yazır və adminə bildirir.
- Host diski konteynerə **yalnız oxuma** (`:ro`) rejimində qoşulur, konteyner root olmayan istifadəçi ilə işləyir.
- VM-də heç bir daxil olan port açılmır — bot Telegram-a özü qoşulur (long polling).

## Layihə strukturu

```
app/main.py        Telegram əmrləri, menyu, cədvəl işləri
app/metrics.py     psutil ilə göstəricilər
app/alerts.py      xəbərdarlıq məntiqi (hədd, cooldown, bərpa)
app/texts.py       mesaj mətnləri
app/config.py      .env-dən ayarlar
tests/             unit testlər
scripts/           Docker quraşdırma və demo skriptləri
docs/              arxitektura diaqramı
```

## Kim nə edib

| Üzv | Etdiyi iş |
|---|---|
| Anar Babayev | RHEL VM, Docker quraşdırma, botun işə salınması |
| Turan Kərimli | Bot kodu və xəbərdarlıq məntiqi |
| Ülvi Nəsibov | Arxitektura diaqramı, README, təqdimat |
