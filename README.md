<div align="center">

# 📚 Catalog Școlar Familie

**Aplicație web self-hosted pentru monitorizarea situației școlare a copiilor: note, calificative, medii pe module, absențe, orar și sincronizare automată cu Adservio.**

[![Publish Docker Image](https://github.com/sharpmindstudio/catalog-scolar/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/sharpmindstudio/catalog-scolar/actions/workflows/docker-publish.yml)
[![Docker Image](https://img.shields.io/docker/v/sharpmindstudio/catalog-scolar?label=Docker%20Hub&logo=docker&color=2496ED)](https://hub.docker.com/r/sharpmindstudio/catalog-scolar)
[![Docker Pulls](https://img.shields.io/docker/pulls/sharpmindstudio/catalog-scolar?logo=docker&color=2496ED)](https://hub.docker.com/r/sharpmindstudio/catalog-scolar)
![Stack](https://img.shields.io/badge/Django-SQLite%20%7C%20Tailwind%20CSS-092E20?logo=django)

[Funcționalități](#-funcționalități) •
[Capturi de ecran](#-capturi-de-ecran) •
[Instalare Docker](#-instalare-rapidă-docker) •
[Sincronizare Adservio](#-sincronizare-adservio-opțional)

<br />

<img src="docs/screenshots/dashboard-dark.png" alt="Dashboard Catalog Școlar - Tema Dark" width="100%" />

</div>

---

## ✨ Funcționalități

| Modul | Ce oferă |
| :--- | :--- |
| 👨‍👧‍👦 **Multi-profil** | Administrare separată pentru unul sau mai mulți copii din aceeași instanță, cu schimbare rapidă din bara laterală. |
| 📊 **Note & Calificative** | Suport complet atât pentru note (`1–10`), cât și pentru calificative (`FB`, `B`, `S`, `I`), cu calcul automat al mediilor pe materii și module școlare. |
| 📅 **Orar & Calendar** | Orar săptămânal configurabil (5 sau 7 zile) și calendar integrat pentru vacanțe, teze și evenimente școlare. |
| 📝 **Evidență Absențe** | Monitorizare absențe motivate/nemotivate cu posibilitatea de a atașa scutiri medicale sau documente justificative. |
| 🔄 **Sincronizare Adservio** | Import automat zilnic (implicit la `14:00`, fus orar `Europe/Bucharest`) sau manual printr-un singur click din setări. |
| 🔐 **Protecție PIN & Teme** | Blocare cu cod PIN pentru paginile de editare și setări (sesiune de 30 min) și două teme vizuale: **Dark** și **White Glass**. |

---

## 🖼️ Capturi de ecran

| Dashboard — Tema Dark | Catalog Note & Medii |
| :---: | :---: |
| <img src="docs/screenshots/dashboard-dark.png" alt="Dashboard Dark" width="100%" /> | <img src="docs/screenshots/catalog-note.png" alt="Catalog Note" width="100%" /> |
| **Orar Săptămânal — Tema White Glass** | **Sincronizare Adservio & Setări** |
| <img src="docs/screenshots/orar-light.png" alt="Orar White Glass" width="100%" /> | <img src="docs/screenshots/setari-sync.png" alt="Setări Adservio" width="100%" /> |

---

## 🚀 Instalare rapidă (Docker)

Imaginea precompilată este disponibilă pe Docker Hub (`sharpmindstudio/catalog-scolar:latest`), fără a fi necesar build-ul local.

### 1. Docker Compose (Recomandat / Portainer)

Creează un fișier `docker-compose.yml` (sau un Stack nou în Portainer):

```yaml
services:
  catalog-scolar:
    image: sharpmindstudio/catalog-scolar:latest
    container_name: catalog-scolar
    restart: unless-stopped
    ports:
      - "8069:8000"
    environment:
      - SECRET_KEY=schimba-cheia-secreta-in-productie
      - DEBUG=False
      - ALLOWED_HOSTS=*
      - CSRF_TRUSTED_ORIGINS=http://localhost:8069
      - TZ=Europe/Bucharest
      # Opțional — doar dacă folosești sincronizarea cu Adservio:
      - ADSERVIO_ELEV_ID=
      - ADSERVIO_CLASA_ID=
      - ADSERVIO_ASC_ID=32
    volumes:
      - catalog_data:/app/data
      - catalog_media:/app/media

volumes:
  catalog_data:
  catalog_media:
```

Pornește containerul și accesează aplicația la **`http://localhost:8069`**:

```bash
docker compose up -d
```

### 2. Docker CLI

```bash
docker run -d \
  --name catalog-scolar \
  --restart unless-stopped \
  -p 8069:8000 \
  -e SECRET_KEY="schimba-cheia-secreta-in-productie" \
  -e CSRF_TRUSTED_ORIGINS="http://localhost:8069" \
  -e TZ="Europe/Bucharest" \
  -v catalog_data:/app/data \
  -v catalog_media:/app/media \
  sharpmindstudio/catalog-scolar:latest
```

---

## ⚙️ Variabile de mediu & Volume

| Variabilă | Implicit | Descriere |
| :--- | :--- | :--- |
| `SECRET_KEY` | *(obligatoriu)* | Cheia secretă Django pentru criptarea sesiunilor și CSRF. |
| `DEBUG` | `False` | Activează/dezactivează modul debug Django. |
| `ALLOWED_HOSTS` | `*` | Domeniile sau IP-urile acceptate de server. |
| `CSRF_TRUSTED_ORIGINS` | `http://localhost:8069` | Origini permise pentru formulare (ex. `https://catalog.domeniu.ro`). |
| `TZ` | `Europe/Bucharest` | Fusul orar folosit de scheduler-ul zilnic și calendar. |
| `ADSERVIO_ELEV_ID` | *(gol)* | Opțional: ID-ul elevului din Adservio. |
| `ADSERVIO_CLASA_ID` | *(gol)* | Opțional: ID-ul clasei din Adservio. |
| `ADSERVIO_ASC_ID` | `32` | Opțional: ID-ul anului școlar din Adservio. |

**Volume persistente:**
- **`/app/data`** — baza de date SQLite (`db.sqlite3`) și fișierul de sesiune Adservio (`adservio_state.json`).
- **`/app/media`** — fotografiile de profil ale copiilor și documentele/scutirile încărcate.

---

## 🔄 Sincronizare Adservio (Opțional)

### Pasul 1: Aflarea ID-urilor din contul Adservio

1. Autentifică-te în [adservio.ro/ro/auth](https://www.adservio.ro/ro/auth) dintr-un browser desktop și deschide pagina de **Note** sau **Absențe**.
2. Deschide **Developer Tools** (`F12`), mergi la tab-ul **Network** și filtrează după **Fetch/XHR**.
3. Reîncarcă pagina (`F5`) și selectează una dintre cererile API trimise către Adservio.
4. Din **Headers → Request URL** sau **Payload**, notează valorile numerice pentru:
   - **`ADSERVIO_ELEV_ID`** (`student_id` / `elev_id`)
   - **`ADSERVIO_CLASA_ID`** (`class_id` / `clasa_id`)
   - **`ADSERVIO_ASC_ID`** (`asc_id` / `school_year_id`, ex. `32`)
5. Adaugă aceste trei variabile în `docker-compose.yml` (sau în Portainer) și repornește containerul.

### Pasul 2: Generarea fișierului `adservio_state.json`

Deoarece Adservio folosește protecție Cloudflare, autentificarea inițială se face o singură dată într-o fereastră reală de browser, folosind comanda integrată din repository:

```bash
git clone [https://github.com/sharpmindstudio/catalog-scolar.git](https://github.com/sharpmindstudio/catalog-scolar.git)
cd catalog-scolar
python -m venv .venv

# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
playwright install chromium
python manage.py sync_adservio --headed
```

Autentifică-te în fereastra Chromium deschisă; după finalizare, sesiunea este salvată automat în **`adservio_state.json`**.

### Pasul 3: Activarea în interfața web

1. Intră în aplicație la **`/setari/`** → secțiunea **Sincronizare Adservio**.
2. Încarcă fișierul **`adservio_state.json`** în panoul **Actualizare sesiune** și apasă **Încarcă JSON**.
3. Apasă **Sincronizează acum** pentru importul inițial; ulterior sincronizarea rulează automat zilnic la ora configurată (implicit `14:00`).

---

## 🛠️ Dezvoltare locală (fără Docker)

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```