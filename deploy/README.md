# School Desk production deployment

এই runbook-এ Linux, systemd, Nginx, Gunicorn ও PostgreSQL ব্যবহার করা হয়েছে। `https://school.example.com/` থেকে React চলে। একই origin-এর `/api/` ও `/admin/` Gunicorn-এ যায়। বিদ্যমান `compose.yaml` লোকাল development-এর জন্য।

## ১. সার্ভার ও environment

- Deployment-এর নির্দিষ্ট Git commit থেকে release checkout রাখুন। `/srv/schooldesk/current` হবে active release-এর path।
- `schooldesk` নামে non-root service user ও group তৈরি করুন। `/srv/schooldesk/shared/static`-এ ওই user-এর write এবং Nginx-এর read অনুমতি দিন। React-এর `dist/`-ও Nginx পড়তে পারবে।
- `deploy/production.env.example` থেকে সার্ভারে `/etc/schooldesk/production.env` বানান। Domain, database host ও credentials পূরণ করুন। ফাইলটি 0600 permissions-এ রাখুন।
- নতুন `DJANGO_SECRET_KEY` তৈরি করুন। আলাদা `DJANGO_JWT_SIGNING_KEY` দিলে সব worker-এ একই মান রাখুন। JWT key পরিবর্তন করলে বর্তমান JWT session-এ আবার sign in লাগবে।
- Gunicorn loopback-এ এবং PostgreSQL private network-এ রাখুন। দূরের PostgreSQL-এর জন্য provider CA ও database hostname দিয়ে `POSTGRES_SSLMODE=verify-full` ব্যবহার করুন। `school_app`-কে প্রয়োজনীয় schema ও table access দিন।
- প্রথম migration-এর আগে database-এ `btree_gist` extension উপলভ্য আছে কি না যাচাই করুন। Django-এর routine migration এটি সক্রিয় করে। Managed database-এ migration role-এর ক্ষমতা সীমিত হলে DB administrator দিয়ে extension তৈরি করান।

`DJANGO_TRUST_HTTPS_PROXY=1` কেবল তখনই ব্যবহার করুন যখন Nginx বিশ্বস্ত proxy এবং সেটি client-এর `X-Forwarded-Proto` header প্রতিস্থাপন করে। Sample config-এ এই প্রতিস্থাপন আছে। [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)

## ২. Build ও database migration

Release-এর root থেকে চালান। Python 3.12 বা পরবর্তী উপযুক্ত সংস্করণ এবং repo-এর `frontend/package.json` অনুযায়ী Node ব্যবহার করুন।

~~~sh
cd /srv/schooldesk/current
(cd frontend && npm ci && npm run build)

python3 -m venv .venv
.venv/bin/python -m pip install './backend[production]'
~~~

নিচের shell function প্রতিটি command-কে Gunicorn service-এর একই production environment file দিয়ে চালায়।

~~~sh
production_manage() {
    sudo systemd-run --wait --pipe --collect         --property=User=schooldesk         --property=Group=schooldesk         --property=EnvironmentFile=/etc/schooldesk/production.env         --setenv=PYTHONDONTWRITEBYTECODE=1         --working-directory=/srv/schooldesk/current/backend         /srv/schooldesk/current/.venv/bin/python manage.py "$@"
}

production_manage check --deploy
production_manage migrate --noinput
production_manage collectstatic --noinput
# নতুন install হলে এবং admin account না থাকলে
production_manage createsuperuser
~~~

প্রথম rollout-এ HSTS 300 সেকেন্ড এবং subdomain/preload flags বন্ধ আছে। `check --deploy` এগুলোর জন্য warning দেখাতে পারে। অন্য warning পর্যালোচনা করে HTTPS ও certificate renewal যাচাই করার পর HSTS মেয়াদ বাড়ান।

## ৩. Gunicorn ও Nginx চালু করা

`deploy/nginx/schooldesk.conf`-এর domain ও certificate path আগে বদলান। DNS এবং trusted TLS certificate প্রস্তুত রাখুন। একই HTTPS hostname `DJANGO_ALLOWED_HOSTS`-এ দিন। নিচের উদাহরণটি `/etc/nginx/conf.d/*.conf` load করা Nginx install-এর জন্য।

~~~sh
sudo install -m 0644 deploy/systemd/schooldesk.service /etc/systemd/system/schooldesk.service
sudo systemctl daemon-reload
sudo systemctl enable --now schooldesk

sudo install -m 0644 deploy/nginx/schooldesk.conf /etc/nginx/conf.d/schooldesk.conf
sudo nginx -t
sudo systemctl reload nginx
~~~

- `/assets/` Vite-এর hashed build files serve করে এবং React routes `index.html`-এ fallback করে। `/static/` Django admin assets serve করে। Static path বদলালে Django `DJANGO_STATIC_ROOT` এবং Nginx alias দুটোই বদলান।
- Private uploads-এর জন্য `DJANGO_MEDIA_ROOT` আলাদা। Public `/media/` route বন্ধ আছে। ছবি বা নথি যুক্ত হলে authenticated Django endpoint বা private object storage থেকে signed link দিয়ে পাঠান। Report card-এর PDF ব্রাউজারে তৈরি হয়।
- HSTS মেয়াদ বদলালে production environment-এর `DJANGO_HSTS_SECONDS` ও Nginx header মিলিয়ে দিন। Sample service-এ দুই Gunicorn worker আছে। Worker বাড়ানোর আগে CPU, memory ও PostgreSQL connection budget মাপুন।
- Release-এর Git commit, Python dependency versions এবং frontend lockfile ধরে রাখুন। পরের release-এর আগে backup নিন। Database migration-এর সঙ্গে আগের app version-এর compatibility যাচাই করলে rollback সহজ হয়।

## ৪. আলাদা origin হলে CORS

একই origin-এর default setup-এ `VITE_API_ORIGIN`, `DJANGO_CORS_ALLOWED_ORIGINS` ও `DJANGO_CSRF_TRUSTED_ORIGINS` খালি থাকবে। আলাদা HTTPS origin ব্যবহারের ক্ষেত্রে একই site-এর subdomain ব্যবহার করুন। উদাহরণে frontend `https://app.example.com` এবং API `https://api.example.com`।

~~~dotenv
# Backend environment
DJANGO_ALLOWED_HOSTS=api.example.com
DJANGO_CORS_ALLOWED_ORIGINS=https://app.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://app.example.com
~~~

~~~sh
cd frontend
VITE_API_ORIGIN=https://api.example.com npm run build
~~~

Origin-এ শুধু scheme ও hostname দিন, যেমন `https://api.example.com`। Browser client তখন cookies-সহ API request পাঠায়। Django নির্দিষ্ট origin থেকে শুধু `/api/`-এর CORS অনুমতি দেয়। বর্তমান refresh cookie `SameSite=Lax`; এই কনফিগারেশন একই site-এর HTTPS subdomain-এর জন্য। [django-cors-headers configuration](https://github.com/adamchainz/django-cors-headers#configuration)

## ৫. Backup ও restore

`pg_dump` এবং `age` ইনস্টল করুন। সার্ভারের বাইরে backup storage রাখুন এবং decryption identity আলাদা secret storage-এ সংরক্ষণ করুন।

1. `deploy/backup.env.example`-এর মান দিয়ে backup job-এর environment তৈরি করুন। `BACKUP_DIR` আগে থেকে তৈরি ও backup user-এর জন্য writable রাখুন।
2. `PGSERVICEFILE`-এ `school_backup` libpq service রাখুন। এতে database host, name, username, TLS এবং আলাদা 0600 passfile-এর path দিন।
3. Schedule থেকে `bash /srv/schooldesk/current/deploy/backup.sh` চালান। Script dump-টি সরাসরি encrypt করে সম্পূর্ণ হলে `.dump.age` publish করে। সফল backup off-host storage-এ কপি ও retention policy প্রয়োগ করুন।
4. আলাদা DB connection alias `school_restore` দিয়ে খালি staging database-এ restore পরীক্ষা করুন।

~~~bash
set -o pipefail
age --decrypt --identity /secure/path/backup-identity.txt /secure/path/school-backup.dump.age |
    pg_restore --dbname="service=school_restore" --no-owner --exit-on-error
~~~

Restore করে enrollment, invoice ও payment count এবং API login যাচাই করুন। Managed PostgreSQL-এ কম data loss দরকার হলে PITR চালু করুন। Private media আলাদা backup-এ রাখুন। [PostgreSQL backup](https://www.postgresql.org/docs/current/app-pgdump.html) · [PITR](https://www.postgresql.org/docs/current/continuous-archiving.html)

## ৬. Security ও load testing

- Production login, logout, reload-এর পর token refresh, একটি React nested route, Django admin static, PDF print ও role-based data access পরীক্ষা করুন।
- HTTPS ingress ও DB-এর network allowlist যাচাই করুন। Login traffic rate limit করুন। একাধিক worker-এ application throttle সমন্বয়ের জন্য shared cache বা proxy-level limit ব্যবহার করুন। Token, cookie, password ও শিক্ষার্থীর ব্যক্তিগত তথ্য log থেকে বাদ দিন।
- `python manage.py flushexpiredtokens` production environment-এ প্রতিদিন চালানোর job রাখুন। Error rate, worker restarts, PostgreSQL connection count ও backup failure-এ alert দিন।
- অনুমোদিত staging origin ও কৃত্রিম ডেটা দিয়ে read-only load test চালান। Staging-এর office test user-এর নতুন access token `K6_ACCESS_TOKEN`-এ inject করুন। Default access token lifetime 5 মিনিট। নিচের script 50 সেকেন্ড চলে এবং প্রাথমিক নমুনা হিসেবে p95 500 ms ও errors 1%-এর নিচে চায়।

~~~sh
export K6_STAGING_URL=https://staging.school.example.com
# Set K6_ACCESS_TOKEN through the secret store before running.
k6 run deploy/load/staging-read.js
~~~

Attendance bulk save, result publication এবং payment recording-এর concurrency আলাদা staging fixtures দিয়ে পরীক্ষা করুন। Retry-তে duplicate records, p95, DB lock wait ও worker memory মাপুন। [k6 thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
