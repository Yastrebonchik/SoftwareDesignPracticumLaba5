# Лабораторная №5. Jenkins

[notes-build](ci/Jenkinsfile.build) собирает приложение на Spring Boot, запускает тесты, формирует отчёт Allure и проверяет код в SonarQube. После успешной проверки Jenkins публикует JAR в Nexus и запускает [notes-deploy](ci/Jenkinsfile.deploy). Эта задача скачивает JAR, сверяет SHA-256 и разворачивает приложение на Ubuntu через [Ansible](ansible/site.yml).

## Запуск и проверка

Нужны Docker Engine с Compose v2+, Python 3.11+, Bash, curl, OpenSSL, ssh-keygen, GNU tar и доступ в интернет. Выполняйте команды из корня проекта. Jenkins использует исходники из текущей папки.

Для запуска необходимо "ознакомиться" с [условиями Nexus Community Edition](https://links.sonatype.com/products/nxrm/ce-eula).

```bash
bash ci/up.sh --accept-nexus-eula
python3 ci/verify.py
```

Первая команда поднимает стенд и настраивает Jenkins. Вторая запускает сборку, ждёт автоматического деплоя и повторно разворачивает ту же версию. При успехе в конце вывода появятся `same release`, контрольная сумма JAR и `health UP`.

## Результаты проверки

| Этап | Результат |
| --- | --- |
| [Jenkins](docs/screenshots/jenkins.png) и [Allure](docs/screenshots/allure.png) | Все 5 тестов прошли. Отчёт `index.html` доступен в артефактах сборки. |
| [SonarQube](docs/screenshots/sonar.png) | Quality Gate пройден, покрытие кода 93,9%. |
| [Nexus](docs/nexus.json) | SHA-256 файла `app.jar` в `notes-releases` совпадает с SHA-256 на сервере. |
| [Ansible](docs/screenshots/deploy.png) | Автоматический деплой прошёл успешно. При повторном деплое `changed=0`. |
| [Приложение](docs/screenshots/app.png) | `/health` вернул `UP`, `/version` совпал с версией сборки. Проверены создание, чтение и удаление заметки в PostgreSQL. |

## Доступ к стенду

Откройте ссылки на машине с Docker. Пароли генерируются при первом запуске.

| Сервис | Логин | Как получить пароль |
| --- | --- | --- |
| [Jenkins](http://127.0.0.1:18080/) | `lab-admin` | `cat ci/.state/jenkins/admin` |
| [SonarQube](http://127.0.0.1:19000/dashboard?id=notes-api) | `admin` | `cat ci/.state/sonar-admin` |
| [Nexus](http://127.0.0.1:18081/) | `admin` | `cat ci/.state/nexus-admin` |
| [Заметки](http://127.0.0.1:18083/) | Вход свободный | — |

Для остановки стенда с сохранением данных выполните `docker compose -f ci/compose.yaml down`.
